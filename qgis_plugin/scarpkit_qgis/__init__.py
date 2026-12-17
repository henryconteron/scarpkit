def classFactory(iface):
    from .plugin import ScarpPlugin

    return ScarpPlugin(iface)
