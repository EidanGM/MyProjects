import math

import inkex
from inkex import (
    Circle,
    Ellipse,
    Group,
    Layer,
    Line,
    PathElement,
    Rectangle,
    TextElement,
    Transform,
    Use,
    bezier,
)


class MiDxfExport(inkex.OutputExtension):
    """Export SVG geometry as AutoCAD-compatible DXF entities."""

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
        pars.add_argument(
            "--export-text",
            type=inkex.Boolean,
            default=True,
            help="Export SVG text as DXF TEXT entities",
        )
        pars.add_argument(
            "--export-fills",
            type=inkex.Boolean,
            default=True,
            help="Export solid SVG fills as DXF HATCH entities",
        )
        pars.add_argument(
            "--scale-factor",
            type=float,
            default=1.0,
            help="Multiply all exported coordinates by this factor",
        )
        pars.add_argument(
            "--target-width",
            type=float,
            default=0,
            help="Scale the drawing to this width in the selected units; 0 disables",
        )
        pars.add_argument(
            "--target-height",
            type=float,
            default=0,
            help="Scale the drawing to this height in the selected units; 0 disables",
        )

    def __init__(self):
        super().__init__()
        self.entities = []
        self.layers = {"0"}
        self.handle = 0x100
        self.current_layer = "0"
        self.output_scale = 1.0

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

    def add_spline(self, points):
        if len(points) < 2:
            return
        points = list(dict.fromkeys(points))
        if len(points) < 2:
            return

        degree = min(3, len(points) - 1)
        knot_count = len(points) + degree + 1
        knots = [index / (knot_count - 1) for index in range(knot_count)]

        self.layers.add(self.current_layer)
        self.add(
            "  0",
            "SPLINE",
            "  5",
            self.next_handle(),
            "100",
            "AcDbEntity",
            "  8",
            self.current_layer,
            "100",
            "AcDbSpline",
            " 70",
            "0",
            " 71",
            str(degree),
            " 72",
            str(knot_count),
            " 73",
            str(len(points)),
            " 74",
            "0",
        )
        for knot in knots:
            self.add(" 40", self.number(knot))
        for x, y in points:
            self.add(" 10", self.number(x), " 20", self.number(y), " 30", "0")

    @staticmethod
    def same_point(first, second):
        return abs(first[0] - second[0]) < 1e-7 and abs(first[1] - second[1]) < 1e-7

    @staticmethod
    def number(value):
        return "{:.8f}".format(value).rstrip("0").rstrip(".") or "0"

    def convert_point(self, point):
        x = self.svg.to_dimensional(point[0], self.options.units)
        y = self.svg.to_dimensional(point[1], self.options.units)
        return x * self.output_scale, y * self.output_scale

    def add_circle(self, center, radius):
        if radius <= 1e-9:
            return
        cx, cy = self.convert_point(center)
        rx = float(self.svg.to_dimensional(radius, self.options.units)) * self.output_scale
        self.layers.add(self.current_layer)
        self.add(
            "  0",
            "CIRCLE",
            "  5",
            self.next_handle(),
            "100",
            "AcDbEntity",
            "  8",
            self.current_layer,
            "100",
            "AcDbCircle",
            " 10",
            self.number(cx),
            " 20",
            self.number(cy),
            " 30",
            "0",
            " 40",
            self.number(rx),
        )

    def add_ellipse(self, center, major, ratio):
        cx, cy = self.convert_point(center)
        mx = float(self.svg.to_dimensional(major[0], self.options.units)) * self.output_scale
        my = float(self.svg.to_dimensional(major[1], self.options.units)) * self.output_scale
        if math.hypot(mx, my) <= 1e-9:
            return
        self.layers.add(self.current_layer)
        self.add(
            "  0",
            "ELLIPSE",
            "  5",
            self.next_handle(),
            "100",
            "AcDbEntity",
            "  8",
            self.current_layer,
            "100",
            "AcDbEllipse",
            " 10",
            self.number(cx),
            " 20",
            self.number(cy),
            " 30",
            "0",
            " 11",
            self.number(mx),
            " 21",
            self.number(my),
            " 31",
            "0",
            " 40",
            self.number(max(ratio, 1e-9)),
            " 41",
            "0",
            " 42",
            "6.283185307179586",
        )

    def add_text(self, node, mat):
        text = "".join(node.itertext()).strip()
        if not text:
            return

        x = float(node.get("x", "0"))
        y = float(node.get("y", "0"))
        point = (Transform(mat) @ node.transform).apply_to_point((x, y))
        cx, cy = self.convert_point(point)

        font_size = None
        if node.style:
            font_size = node.style.get("font-size")
        if not font_size:
            font_size = node.get("font-size")
        if not font_size:
            inline_style = node.get("style", "")
            for declaration in inline_style.split(";"):
                if ":" in declaration:
                    name, value = declaration.split(":", 1)
                    if name.strip() == "font-size":
                        font_size = value.strip()
                        break
        try:
            height = float(self.svg.to_dimensional(str(font_size or "12px"), self.options.units))
        except (AttributeError, TypeError, ValueError):
            height = float(self.svg.to_dimensional("12px", self.options.units))
        height *= self.output_scale
        if height <= 1e-9:
            return

        text_transform = Transform(mat) @ node.transform
        rotation = 0.0
        if getattr(text_transform, "rotation", None) is not None:
            rotation = math.degrees(text_transform.rotation)

        text = text.replace("\r", " ").replace("\n", " ")
        self.layers.add(self.current_layer)
        self.add(
            "  0",
            "TEXT",
            "  5",
            self.next_handle(),
            "100",
            "AcDbEntity",
            "  8",
            self.current_layer,
            "100",
            "AcDbText",
            " 10",
            self.number(cx),
            " 20",
            self.number(cy),
            " 30",
            "0",
            " 40",
            self.number(height),
            "  1",
            text,
            " 50",
            self.number(rotation),
        )

    def node_has_solid_fill(self, node):
        fill = node.style.get("fill")
        if fill is None:
            fill = "black"
        return str(fill).strip().lower() not in ("", "none", "transparent")

    def add_ellipse_hatch(self, center, major, minor):
        major_length = math.hypot(*major)
        if major_length <= 1e-9:
            return
        ux = major[0] / major_length
        uy = major[1] / major_length
        vx = -uy
        vy = ux
        points = []
        for index in range(64):
            angle = 2 * math.pi * index / 64
            px = center[0] + major_length * math.cos(angle) * ux + minor * math.sin(angle) * vx
            py = center[1] + major_length * math.cos(angle) * uy + minor * math.sin(angle) * vy
            points.append(self.convert_point((px, py)))
        points.append(points[0])
        self.add_hatch(points)

    def add_hatch(self, points):
        closed = len(points) > 2 and self.same_point(points[0], points[-1])
        if closed:
            points = points[:-1]
        if len(points) < 3:
            return

        # LibreCAD and older CAD applications expect each boundary vertex once
        # and use the closed flag instead of a repeated first vertex.
        points = list(points)

        seed_x, seed_y = points[0]
        self.layers.add(self.current_layer)
        self.add(
            "  0",
            "HATCH",
            "  5",
            self.next_handle(),
            "100",
            "AcDbEntity",
            "  8",
            self.current_layer,
            "100",
            "AcDbHatch",
            " 10",
            self.number(seed_x),
            " 20",
            self.number(seed_y),
            " 30",
            "0",
            "  2",
            "SOLID",
            " 70",
            "1",
            " 71",
            "0",
            " 91",
            "1",
            " 92",
            "1",
            " 72",
            "1",
            " 73",
            "1" if closed else "0",
            " 93",
            str(len(points)),
        )
        for x, y in points:
            self.add(" 10", self.number(x), " 20", self.number(y))
        self.add(" 97", "0", " 75", "0", " 76", "1", " 98", "1")
        self.add(" 10", self.number(seed_x), " 20", self.number(seed_y))

    def configure_output_scale(self):
        width_px = float(self.svg.viewport_width)
        height_px = float(self.svg.viewport_height)
        width_units = float(self.svg.to_dimensional(width_px, self.options.units))
        height_units = float(self.svg.to_dimensional(height_px, self.options.units))

        if self.options.target_width > 0:
            self.output_scale = float(self.options.target_width) / width_units
        elif self.options.target_height > 0:
            self.output_scale = float(self.options.target_height) / height_units
        else:
            self.output_scale = max(float(self.options.scale_factor), 0.0)
        if self.output_scale <= 0:
            self.output_scale = 1.0

    def transform_circle(self, node, mat):
        combined = Transform(mat) @ node.transform
        cx = float(node.get("cx", "0"))
        cy = float(node.get("cy", "0"))
        radius = float(node.get("r", "0"))
        center = combined.apply_to_point((cx, cy))

        edge = combined.apply_to_point((cx + radius, cy))
        edge_y = combined.apply_to_point((cx, cy + radius))
        rx = math.dist(center, edge)
        ry = math.dist(center, edge_y)
        if abs(rx - ry) < 1e-7:
            self.add_circle(center, rx)
            if self.options.export_fills and self.node_has_solid_fill(node):
                self.add_ellipse_hatch(center, (rx, 0), rx)
            return

        major_length = max(rx, ry)
        if rx >= ry:
            major = (edge[0] - center[0], edge[1] - center[1])
        else:
            major = (edge_y[0] - center[0], edge_y[1] - center[1])
        minor = min(rx, ry)
        self.add_ellipse(center, major, minor / max(rx, ry))
        if self.options.export_fills and self.node_has_solid_fill(node):
            self.add_ellipse_hatch(center, major, minor)

    def process_shape(self, node, mat):
        if isinstance(node, TextElement):
            if self.options.export_text:
                self.add_text(node, mat)
            return

        if not isinstance(node, (PathElement, Rectangle, Line, Circle, Ellipse)):
            return

        if isinstance(node, Circle):
            self.transform_circle(node, mat)
            return

        if isinstance(node, Ellipse):
            combined = Transform(mat) @ node.transform
            cx = float(node.get("cx", "0"))
            cy = float(node.get("cy", "0"))
            rx = float(node.get("rx", "0"))
            ry = float(node.get("ry", "0"))
            center = combined.apply_to_point((cx, cy))
            edge = combined.apply_to_point((cx + rx, cy))
            edge_y = combined.apply_to_point((cx, cy + ry))
            major_edge = edge if math.dist(center, edge) >= math.dist(center, edge_y) else edge_y
            major = (major_edge[0] - center[0], major_edge[1] - center[1])
            major_length = math.hypot(*major)
            minor_length = min(math.dist(center, edge), math.dist(center, edge_y))
            if major_length > 1e-9:
                self.add_ellipse(center, major, minor_length / major_length)
                if self.options.export_fills and self.node_has_solid_fill(node):
                    self.add_ellipse_hatch(center, major, minor_length)
            return

        combined = Transform(mat) @ node.transform
        path = node.path.to_superpath().transform(combined)
        bezier.cspsubdiv(path, max(self.options.tolerance, 0.001))

        for subpath in path:
            points = [self.convert_point(segment[1]) for segment in subpath]
            is_closed = self.same_point(points[0], points[-1])
            path_text = str(node.path).upper()
            if any(command in path_text for command in ("C", "Q", "A")):
                self.add_spline(points)
            else:
                self.add_polyline(points, is_closed)
            if self.options.export_fills and self.node_has_solid_fill(node):
                hatch_points = [self.convert_point(segment[1]) for segment in subpath]
                self.add_hatch(hatch_points)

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
        self.configure_output_scale()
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
        stream.write(("\n".join(output) + "\n").encode("ascii", errors="replace"))


if __name__ == "__main__":
    MiDxfExport().run()
