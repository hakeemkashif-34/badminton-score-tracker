"""The small start-up window on the Mac: the link to open on the phone, a QR
code to scan with the phone camera, and what the phone can do.

run_game.py starts it as its own program, so closing it doesn't stop the game:

    python -m badminton_tracker.phone_link.window --shown URL --qr URL [--fallback URL]
"""

import argparse

from badminton_tracker.phone_link.links import PhoneLinks, qr_matrix, window_text

BACKGROUND = "#111116"
TEXT = "#ffffff"
SOFT_TEXT = "#c9c9d1"
LINK = "#5aa9ff"
FONT = "Helvetica"
QR_SQUARE = 6  # pixels per QR square


def draw_qr(canvas, matrix):
    canvas.create_rectangle(0, 0, len(matrix) * QR_SQUARE, len(matrix) * QR_SQUARE, fill="#ffffff", width=0)
    for row, values in enumerate(matrix):
        for column, value in enumerate(values):
            if value:
                x, y = column * QR_SQUARE, row * QR_SQUARE
                canvas.create_rectangle(x, y, x + QR_SQUARE, y + QR_SQUARE, fill="#000000", width=0)


def show(links):
    import tkinter as tk

    headline, shown, *rest = window_text(links)
    fallback = rest.pop(0) if links.fallback else ""
    heading, *items = rest

    root = tk.Tk()
    root.title("Phone scoreboard")
    root.configure(background=BACKGROUND, padx=28, pady=24)
    root.resizable(False, False)

    def label(text, size, colour=TEXT, weight="normal", **pack):
        widget = tk.Label(root, text=text, font=(FONT, size, weight), fg=colour, bg=BACKGROUND, justify="left")
        widget.pack(anchor=pack.pop("anchor", "center"), **pack)
        return widget

    label(headline, 20, weight="bold", pady=(0, 10))
    label(shown, 26, LINK, "bold")
    if fallback:
        label(fallback, 13, SOFT_TEXT, pady=(2, 0))

    matrix = qr_matrix(links.qr)
    size = len(matrix) * QR_SQUARE
    canvas = tk.Canvas(root, width=size, height=size, highlightthickness=0, bg="#ffffff")
    canvas.pack(pady=16)
    draw_qr(canvas, matrix)
    label("Scan with the phone camera", 13, SOFT_TEXT, pady=(0, 14))

    label(heading, 16, weight="bold", anchor="w")
    for item in items:
        label(item, 16, anchor="w", pady=(4, 0))

    tk.Button(root, text="Close", command=root.destroy, font=(FONT, 15)).pack(pady=(18, 0))

    # In the middle of the screen, on top of the camera and game windows at first.
    root.update_idletasks()
    x = (root.winfo_screenwidth() - root.winfo_reqwidth()) // 2
    y = (root.winfo_screenheight() - root.winfo_reqheight()) // 3
    root.geometry(f"+{x}+{y}")
    root.attributes("-topmost", True)
    root.after(1500, lambda: root.attributes("-topmost", False))
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description="Show the phone scoreboard link and QR code")
    parser.add_argument("--shown", required=True)
    parser.add_argument("--qr", required=True)
    parser.add_argument("--fallback", default="")
    args = parser.parse_args()
    show(PhoneLinks(shown=args.shown, qr=args.qr, fallback=args.fallback))


if __name__ == "__main__":
    main()
