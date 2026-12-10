import inkex
from inkex import Group, Layer, Use, PathElement, Rectangle, Line, Circle, Ellipse
from inkex import Transform, bezier


class MiDxfExport(inkex.OutputExtension):
    """Export SVG geometry as AutoCAD-compatible DXF polylines."""

    def add_arguments(self, pars):
        pars.add_argument(
            "--units",
            choices=("mm", "cm", "m", "in", "ft", "px"),
            default="mm",
            help="Units used for DXF coordinates",
        )
        pars.add_argument(
            "--tolerance",
            type=float,
            default=0.1,
            help="Curve flattening tolerance in document pixels",
        )

    def __init__(self):
        super().__init__()
        self.entities = []
        self.layers = {"0"}
        self.handle = 0x100
        self.current_layer = "0"

    def add(self, *lines):
        self.entities.extend(str(line) for line in lines)

    def next_handle(self):
        self.handle += 1
        return format(self.handle, "X")

    def dxf_layer_name(self, name):
        name = (name or "0").strip().replace(" ", "_")
        return name or "0"

    def add_polyline(self, points, closed):
        if len(points) < 2:
            return

        if closed and self.same_point(points[0], points[-1]):
            points = points[:-1]
        if len(points) < 2:
            return

        self.layers.add(self.current_layer)
        self.add(
            "  0",
            "LWPOLYLINE",
            "  5",
            self.next_handle(),
            "100",
            "AcDbEntity",
            "  8",
            self.current_layer,
            "100",
            "AcDbPolyline",
            " 90",
            len(points),
            " 70",
            1 if closed else 0,
        )
        for x, y in points:
            self.add(" 10", self.number(x), " 20", self.number(y))

    @staticmethod
    def same_point(first, second):
        return abs(first[0] - second[0]) < 1e-7 and abs(first[1] - second[1]) < 1e-7

    @staticmethod
    def number(value):
        return "{:.8f}".format(value).rstrip("0").rstrip(".") or "0"

    def convert_point(self, point):
        x = self.svg.to_dimensional(point[0], self.options.units)
        y = self.svg.to_dimensional(point[1], self.options.units)
        return x, y

    def process_shape(self, node, mat):
        if not isinstance(node, (PathElement, Rectangle, Line, Circle, Ellipse)):
            return

        path = node.path.to_superpath().transform(Transform(mat) @ node.transform)
        bezier.cspsubdiv(path, max(self.options.tolerance, 0.001))

        for subpath in path:
            points = [self.convert_point(segment[1]) for segment in subpath]
            self.add_polyline(points, self.same_point(points[0], points[-1]))

    def process_group(self, group, mat=None):
        if mat is None:
            xscale = self.svg.viewport_width / self.svg.viewbox_width
            yscale = self.svg.viewport_height / self.svg.viewbox_height
            mat = Transform(
                [
                    [xscale, 0.0, 0.0],
                    [
                        0.0,
                        -yscale,
                        self.svg.viewbox_height * yscale,
                    ],
                ]
            )

        previous_layer = self.current_layer
        if isinstance(group, Layer):
            if group.style("display") == "none":
                return
            self.current_layer = self.dxf_layer_name(group.label)

        group_mat = Transform(mat)
        transform = group.get("transform")
        if transform:
            group_mat @= Transform(transform)

        for node in group:
            if isinstance(node, Group):
                self.process_group(node, group_mat)
            elif isinstance(node, Use):
                continue
            else:
                self.process_shape(node, group_mat)
        self.current_layer = previous_layer

    def header(self):
        unit_codes = {"px": 0, "in": 1, "ft": 2, "mm": 4, "cm": 5, "m": 6}
        return [
            "  0",
            "SECTION",
            "  2",
            "HEADER",
            "  9",
            "$ACADVER",
            "  1",
            "AC1014",
            "  9",
            "$INSUNITS",
            " 70",
            str(unit_codes[self.options.units]),
            "  0",
            "ENDSEC",
            "  0",
            "SECTION",
            "  2",
            "TABLES",
            "  0",
            "TABLE",
            "  2",
            "LAYER",
            " 70",
            str(len(self.layers)),
        ]

    def footer(self):
        return [
            "  0",
            "ENDTAB",
            "  0",
            "ENDSEC",
            "  0",
            "SECTION",
            "  2",
            "ENTITIES",
            *self.entities,
            "  0",
            "ENDSEC",
            "  0",
            "EOF",
        ]

    def save(self, stream):
        self.process_group(self.svg)

        output = self.header()
        for index, layer in enumerate(sorted(self.layers), start=1):
            output.extend(
                [
                    "  0",
                    "LAYER",
                    "  5",
                    format(0x200 + index, "X"),
                    "100",
                    "AcDbSymbolTableRecord",
                    "100",
                    "AcDbLayerTableRecord",
                    "  2",
                    layer,
                    " 70",
                    "0",
                    " 62",
                    "7",
                    "  6",
                    "CONTINUOUS",
                ]
            )
        output.extend(self.footer())
        stream.write(("\n".join(output) + "\n").encode("ascii"))


if __name__ == "__main__":
    MiDxfExport().run()
