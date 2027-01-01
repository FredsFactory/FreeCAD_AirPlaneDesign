"""Where the mouse is on a plane of the model: a big invisible square in the scene, picked like any object.

The obvious way, reading the ray of the mouse in a ``SoCallback`` and meeting it with the plane, gives a wrong ray when the ray goes through an object
that has a placement (a plan image): Coin then hands the callback the ray in the frame of that object (shifted by its placement), and only over the
object. The picked point of a ``SoRayPickAction`` is always in the world frame, so the plane is made a real (invisible) object of the scene and its
picked point is read. It also works with a perspective camera, and needs no view direction.

``PickPlane(viewer, group)`` adds the square under ``group`` (a node of the scene graph that is not culled for picking); ``setPlane(point, normal)``
puts it; ``hit(position)`` (Coin pixels) is the world point of the plane under the mouse, or None; ``remove()`` takes it out.
"""

__title__ = "AirPlaneDesign - the mouse on a plane"

import FreeCAD

try:
    from pivy import coin
except ImportError:  # pragma: no cover - no interface
    coin = None

SIZE = 1.0e5  # mm: half the side of the square (the model fits in it)


class PickPlane:
    def __init__(self, viewer, group, size=SIZE):
        self.viewer, self.group, self.size = viewer, group, size
        self.sep = coin.SoSeparator()
        self.sep.pickCulling.setValue(coin.SoSeparator.OFF)
        material = coin.SoMaterial()
        material.transparency.setValue(1.0)  # not seen, still picked
        self.coords = coin.SoCoordinate3()
        face = coin.SoFaceSet()
        face.numVertices.setValue(4)
        for node in (material, self.coords, face):
            self.sep.addChild(node)
        group.addChild(self.sep)

    def setPlane(self, point, normal):
        """The plane through ``point`` of normal ``normal`` (world frame)."""
        normal = normal * (1.0 / normal.Length)
        helper = FreeCAD.Vector(1, 0, 0) if abs(normal.x) < 0.9 else FreeCAD.Vector(0, 1, 0)
        u = normal.cross(helper)
        u = u * (1.0 / u.Length)
        v = normal.cross(u)
        corners = [point + u * self.size + v * self.size, point - u * self.size + v * self.size, point - u * self.size - v * self.size, point + u * self.size - v * self.size]
        self.coords.point.setValues(0, 4, [(c.x, c.y, c.z) for c in corners])

    def hit(self, position):
        """The world point of the plane under ``position`` (Coin pixels), or None."""
        manager = self.viewer.getSoRenderManager()
        action = coin.SoRayPickAction(manager.getViewportRegion())
        action.setPoint(coin.SbVec2s(int(position[0]), int(position[1])))
        action.setPickAll(True)  # whatever is in front of the plane (a plan image, the wing) must not hide it
        action.apply(manager.getSceneGraph())  # the action stays alive while the picked points are read
        points = action.getPickedPointList()
        for i in range(points.getLength()):
            picked = points[i]
            path = picked.getPath()
            if path is not None and path.findNode(self.sep) >= 0:
                return FreeCAD.Vector(*picked.getPoint().getValue())
        return None

    def remove(self):
        try:
            self.group.removeChild(self.sep)
        except Exception:  # noqa: BLE001 - the view is already closed  # nosec B110
            pass
