"""Stationing and swath sampling along connected lines in the DEM CRS."""

import numpy as np
from qgis.core import (
    QgsCoordinateTransform,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
)

from .engine import _axis, _reduce_swath
from .raster import Transect, check_sample_count, sample_profile_grid, straight_grid


class ProfilePath:
    def __init__(self, geometry, source_crs, dem_crs, xy_to_m):
        if geometry.isEmpty() or not source_crs.isValid():
            raise ValueError("La línea debe tener geometría y un CRS válido.")
        line = QgsGeometry(geometry)
        line.convertToStraightSegment()
        if line.isMultipart():
            line = line.mergeLines()
        if line.isEmpty() or line.isMultipart():
            raise ValueError("Selecciona una línea continua, sin tramos desconectados.")
        transform = QgsCoordinateTransform(source_crs, dem_crs, QgsProject.instance())
        if line.transform(transform) != 0:
            raise ValueError("No se pudo transformar la línea al CRS del DEM.")
        points = np.asarray([(p.x(), p.y()) for p in line.asPolyline()], dtype=float)
        if len(points) < 2 or not np.isfinite(points).all():
            raise ValueError("La línea debe tener al menos dos vértices válidos.")
        lengths = np.linalg.norm(np.diff(points, axis=0), axis=1) * xy_to_m
        keep = lengths > 0
        if not keep.any():
            raise ValueError("La línea debe tener longitud positiva.")
        self.points = points[np.r_[True, keep]]
        self.stations = np.r_[0, np.cumsum(lengths[keep])]
        self.length = self.stations[-1]
        self.crs = dem_crs
        self.xy_to_m = xy_to_m
        self.geometry = self.line_geometry(self.points)
        self.closed = np.array_equal(self.points[0], self.points[-1])
        self.is_straight = self._follows_chord()

    def _follows_chord(self):
        if self.closed:
            return False
        if len(self.points) == 2:
            return True
        chord = self.points[-1] - self.points[0]
        direction = chord / np.linalg.norm(chord)
        relative = self.points - self.points[0]
        lateral = relative @ np.array([-direction[1], direction[0]])
        tolerance = 4 * np.spacing(np.max(np.abs(self.points)))
        return bool(np.max(np.abs(lateral)) <= tolerance and
                    np.all(np.diff(relative @ direction) > 0))

    @staticmethod
    def line_geometry(points):
        return QgsGeometry.fromPolylineXY([QgsPointXY(*point) for point in points])

    def coordinates(self, distances):
        return np.stack(
            [np.interp(distances, self.stations, axis) for axis in self.points.T],
            axis=-1,
        )

    def tangents(self, distances):
        # Estimate the local direction across bends using the same half-span
        # as the single-station scarp workflow.
        delta = min(5.0, self.length * 0.05)
        before, after = distances - delta, distances + delta
        if self.closed:
            before, after = before % self.length, after % self.length
        along = self.coordinates(after) - self.coordinates(before)
        norms = np.linalg.norm(along, axis=1)
        # A line can double back within the look-ahead span.
        missing = norms == 0
        if missing.any():
            segment = np.searchsorted(self.stations[1:], distances[missing], side="right")
            segment = np.minimum(segment, len(self.points) - 2)
            along[missing] = self.points[segment + 1] - self.points[segment]
            norms[missing] = np.linalg.norm(along[missing], axis=1)
        return along / norms[:, None]

    def sample(self, dataset, band, elevation_unit, width, step):
        if self.is_straight:
            transect = Transect(self.points[0], self.points[-1], width, step)
            distance, east, north = straight_grid(transect, self.xy_to_m)
            distance = distance - distance[0]
            direction = transect.direction
        else:
            distance, east, north = self._curved_grid(width, step)
            direction = self.tangents(np.array([self.length / 2]))[0]
        sampled = sample_profile_grid(dataset, band, east, north, elevation_unit)
        azimuth = float(np.degrees(np.arctan2(*direction)) % 360)
        swath = _reduce_swath(sampled, distance, width, azimuth)
        swath.unit = "m"
        return swath

    def _curved_grid(self, width, step):
        check_sample_count(self.length, width, step)
        roundoff = 4 * np.spacing(np.max(np.abs(self.points))) * self.xy_to_m
        distance = _axis(self.length, step, span_roundoff=roundoff) + self.length / 2
        distance[0], distance[-1] = 0.0, self.length
        vectors = np.diff(self.points, axis=0)
        unit_vectors = vectors / np.linalg.norm(vectors, axis=1)[:, None]
        bends = self.stations[1:-1][np.linalg.norm(np.diff(unit_vectors, axis=0), axis=1) > 1e-10]
        if bends.size:
            # Keep the actual vertex where it coincides with a regular sample.
            following = np.searchsorted(bends, distance)
            left = bends[np.maximum(following - 1, 0)]
            right = bends[np.minimum(following, len(bends) - 1)]
            keep = np.minimum(abs(distance - left), abs(distance - right)) > roundoff
            keep[[0, -1]] = True
            distance = np.union1d(distance[keep], bends)
        offsets = _axis(width, step)[:, None, None] / self.xy_to_m
        if distance.size * len(offsets) > 1_000_000:
            raise ValueError("Los vértices y el ancho superan un millón de muestras. Reduce el ancho o aumenta el paso.")
        centers = self.coordinates(distance)
        across = self.tangents(distance)[:, ::-1] * np.array([-1.0, 1.0])
        east, north = np.moveaxis(centers + offsets * across, -1, 0)
        return distance, east, north

    def transects(self, spacing, length, azimuth=None, *, relative_angle=90.0):
        # Start at the start vertex and include the end only when it lies on
        # the regular spacing, allowing for small projected-coordinate errors.
        tolerance = max(1e-10 * spacing, 4 * np.spacing(np.max(np.abs(self.points))) * self.xy_to_m)
        count = int(np.floor((self.length + tolerance) / spacing)) + 1
        single_midpoint = count == 1
        if self.closed and count > 1 and abs((count - 1) * spacing - self.length) <= tolerance:
            count -= 1
        if count > 500:
            raise ValueError("La serie supera 500 transectos. Aumenta la separación.")
        stations = np.minimum(np.arange(count) * spacing, self.length)
        if single_midpoint:
            stations[0] = self.length / 2
        if azimuth is None:
            tangent = self.tangents(stations)
            normal = tangent[:, ::-1] * np.array([1.0, -1.0])
            angle = np.radians(relative_angle)
            direction = np.cos(angle) * tangent + np.sin(angle) * normal
        else:
            angle = np.radians(azimuth)
            direction = np.array([np.sin(angle), np.cos(angle)])
        center = self.coordinates(stations)
        offset = direction * (length / (2 * self.xy_to_m))
        return stations, center - offset, center + offset
