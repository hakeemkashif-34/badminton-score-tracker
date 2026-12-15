"""The small start-up window on the Mac: 2 short lines and a big QR code
that opens the phone scoreboard.

run_game.py starts it as its own program, so closing it doesn't stop the game:

    python -m badminton_tracker.phone_link.window --qr URL
"""

import argparse

from badminton_tracker.phone_link.links import qr_matrix, qr_square, window_text

BACKGROUND = "#111116"
TEXT = "#ffffff"
SOFT_TEXT = "#c9c9d1"
FONT = "Helvetica"


def draw_qr(canvas, matrix, square):
    for row, values in enumerate(matrix):
        for column, value in enumerate(values):
            if value:
                x, y = column * square, row * square
                canvas.create_rectangle(x, y, x + square, y + square, fill="#000000", width=0)


def show(link):
    import tkinter as tk

    headline, scan = window_text()
    root = tk.Tk()
    root.title("Phone scoreboard")
    root.configure(background=BACKGROUND, padx=36, pady=28)
    root.resizable(False, False)

    tk.Label(root, text=headline, font=(FONT, 24, "bold"), fg=TEXT, bg=BACKGROUND).pack()
    tk.Label(root, text=scan, font=(FONT, 17), fg=SOFT_TEXT, bg=BACKGROUND).pack(pady=(6, 20))

    matrix = qr_matrix(link)
    square = qr_square(matrix)
    size = len(matrix) * square
    canvas = tk.Canvas(root, width=size, height=size, highlightthickness=0, bg="#ffffff")
    canvas.pack()
    draw_qr(canvas, matrix, square)

    # In the middle of the screen, on top of the camera and game windows at first.
    root.update_idletasks()
    x = (root.winfo_screenwidth() - root.winfo_reqwidth()) // 2
    y = (root.winfo_screenheight() - root.winfo_reqheight()) // 3
    root.geometry(f"+{x}+{y}")
    root.attributes("-topmost", True)
    root.after(1500, lambda: root.attributes("-topmost", False))
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description="Show a QR code that opens the phone scoreboard")
    parser.add_argument("--qr", required=True, help="the link the QR code opens")
    show(parser.parse_args().qr)


if __name__ == "__main__":
    main()
