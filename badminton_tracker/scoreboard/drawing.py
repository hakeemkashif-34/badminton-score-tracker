"""Small canvas drawing helpers used by the scoreboard."""


def blend_colours(first_colour, second_colour, amount):
    """Mix two "#rrggbb" colours. amount 0 gives the first, 1 gives the second."""
    first_rgb = [int(first_colour[i:i + 2], 16) for i in (1, 3, 5)]
    second_rgb = [int(second_colour[i:i + 2], 16) for i in (1, 3, 5)]
    mixed_rgb = [
        round(first + (second - first) * amount)
        for first, second in zip(first_rgb, second_rgb)
    ]
    return "#" + "".join(f"{channel:02x}" for channel in mixed_rgb)


def rounded_rectangle(canvas, x1, y1, x2, y2, radius, **options):
    """Draw a rectangle with rounded corners.

    Tkinter has no rounded rectangle, so this draws a smoothed polygon.
    With smoothing on, Tk curves around each corner point, starting halfway
    along the edges next to it. Placing points 2 * radius from each corner
    gives a curve of about that radius, and the edges stay straight.
    """
    # Whole pixels keep the straight edges from wobbling by a pixel.
    x1, y1, x2, y2 = round(x1), round(y1), round(x2), round(y2)
    offset = round(min(2 * radius, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + offset, y1, x2 - offset, y1, x2, y1,
        x2, y1 + offset, x2, y2 - offset, x2, y2,
        x2 - offset, y2, x1 + offset, y2, x1, y2,
        x1, y2 - offset, x1, y1 + offset, x1, y1,
    ]
    options.setdefault("joinstyle", "round")  # avoids small spikes on thick borders
    return canvas.create_polygon(points, smooth=True, **options)


def draw_shuttle(canvas, centre_x, centre_y, size, direction, colour, outline):
    """Draw a shuttlecock lying on its side.

    direction is +1 for the cork on the right, -1 for the cork on the left.
    """
    cork_radius = size * 0.18
    cork_x = centre_x + direction * size * 0.32
    skirt_start_x = cork_x - direction * cork_radius * 0.6
    skirt_end_x = centre_x - direction * size * 0.5
    narrow_half_height = size * 0.13
    wide_half_height = size * 0.36

    canvas.create_polygon(
        skirt_start_x, centre_y - narrow_half_height,
        skirt_end_x, centre_y - wide_half_height,
        skirt_end_x, centre_y + wide_half_height,
        skirt_start_x, centre_y + narrow_half_height,
        fill=colour, outline=outline, width=1.5,
    )
    # Two feather lines across the skirt.
    for fraction in (0.33, 0.66):
        line_x = skirt_start_x + (skirt_end_x - skirt_start_x) * fraction
        line_half_height = narrow_half_height + (wide_half_height - narrow_half_height) * fraction
        canvas.create_line(
            line_x, centre_y - line_half_height, line_x, centre_y + line_half_height,
            fill=outline, width=1,
        )
    canvas.create_oval(
        cork_x - cork_radius, centre_y - cork_radius,
        cork_x + cork_radius, centre_y + cork_radius,
        fill=colour, outline=outline, width=1.5,
    )
