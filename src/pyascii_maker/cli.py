#!/usr/bin/env python3
"""
Advanced ASCII Art Generator
Features inspired by Ascify-Art: RGB limiting, saturation, rendered image export,
custom fonts, character pixel sizing, scale factor, batch processing, custom char sets.
"""

import os
import sys
import time
import glob
import argparse
from pathlib import Path

try:
    import pyfiglet
except ImportError:
    print("Installing pyfiglet...")
    os.system(f"{sys.executable} -m pip install pyfiglet -q")
    import pyfiglet

try:
    from PIL import Image, ImageSequence, ImageDraw, ImageFont, ImageEnhance
except ImportError:
    print("Installing Pillow...")
    os.system(f"{sys.executable} -m pip install Pillow -q")
    from PIL import Image, ImageSequence, ImageDraw, ImageFont, ImageEnhance

CHAR_SETS = {
    "standard": list("$@B%8&WM#*oahkbdpqwmZO0QLCJUYXzcvunxrjft/\\|()1{}[]?-_+~<>i!lI;:,\"^`'. "),
    "detailed": list("$@B%8&WM#*oahkbdpqwmZO0QLCJUYXzcvunxrjft/\\|()1{}[]?-_+~<>i!lI;:,\"^`'. "),
    "blocks": ["█", "▓", "▒", "░", " "],
    "binary": ["1", "0"],
    "minimal": ["#", ".", " "],
    "braille": [chr(c) for c in range(0x28FF, 0x2800 - 1, -1)][:16] + [" "],
    "matrix": list("ﾊﾐﾋｰｳｼﾅﾓﾆｻﾜﾂｵﾘｱﾎﾃﾏｹﾒｴｶｷﾑﾕﾗｾﾈｽﾀﾇﾍ"),
}

COLOR_THEMES = {
    "rainbow": lambda i, total: f"\033[38;2;{int(255*i/total)};{int(128*(1-abs(i/total-0.5)*2))};{int(255*(1-i/total))}m",
    "gold": lambda i, total: f"\033[38;2;{min(255, int(200+55*i/total))};{min(200, int(150+50*i/total))};0m",
    "cyan": lambda i, total: "\033[38;2;0;255;255m",
    "green": lambda i, total: "\033[38;2;0;255;0m",
    "red": lambda i, total: "\033[38;2;255;0;0m",
    "none": lambda i, total: "",
}


class ASCIIArtGenerator:
    def __init__(self, char_set="standard", custom_chars=None, width=80, color=True,
                 contrast=1.0, brightness=1.0, saturation=1.0, invert=False,
                 rgb_cap=None, char_width=10, char_height=18, scale_factor=0.09,
                 font_path=None, font_size=15, background="black"):
        if custom_chars:
            self.chars = list(custom_chars)
        else:
            self.chars = CHAR_SETS.get(char_set, CHAR_SETS["standard"])
        self.width = width
        self.color = color
        self.contrast = contrast
        self.brightness = brightness
        self.saturation = saturation
        self.invert = invert
        self.rgb_cap = rgb_cap or (255, 255, 255)
        self.char_width = char_width
        self.char_height = char_height
        self.scale_factor = scale_factor
        self.font_path = font_path
        self.font_size = font_size
        self.background = background

    def _get_char(self, brightness_val, shift=0):
        chars = self.chars
        if shift:
            chars = chars[shift % len(chars):] + chars[:shift % len(chars)]
        idx = int(brightness_val / 255 * (len(chars) - 1))
        if self.invert:
            idx = len(chars) - 1 - idx
        return chars[min(idx, len(chars) - 1)]

    def _clamp_rgb(self, r, g, b):
        cr, cg, cb = self.rgb_cap
        return min(r, cr), min(g, cg), min(b, cb)

    def _apply_rgb_cap(self, r, g, b):
        if self.rgb_cap == (255, 255, 255):
            return r, g, b
        return self._clamp_rgb(r, g, b)

    def image_to_ascii(self, img, shift=0):
        w, h = img.size
        aspect_ratio = 0.55
        new_h = max(1, int((h / w) * self.width * aspect_ratio))
        img_resized = img.resize((self.width, new_h))
        img_mode = img_resized.convert("RGB") if self.color else img_resized.convert("L")

        lines = []
        for y in range(new_h):
            line = ""
            for x in range(self.width):
                pixel = img_mode.getpixel((x, y))
                if self.color:
                    r, g, b = pixel[:3]
                    r, g, b = self._apply_rgb_cap(r, g, b)
                    bright = (0.2126 * r + 0.7152 * g + 0.0722 * b) * self.brightness
                    bright = min(255, max(0, (bright - 128) * self.contrast + 128))
                    char = self._get_char(bright, shift)
                    line += f"\033[38;2;{r};{g};{b}m{char}"
                else:
                    gray = pixel if isinstance(pixel, int) else pixel[0]
                    gray = min(255, max(0, (gray * self.brightness - 128) * self.contrast + 128))
                    line += self._get_char(gray, shift)
            lines.append(line + ("\033[0m" if self.color else ""))
        return "\n".join(lines)

    def image_to_rendered(self, img, shift=0):
        w, h = img.size
        scaled_w = int(self.scale_factor * w)
        scaled_h = int(self.scale_factor * h * (self.char_width / self.char_height))
        scaled_w = max(1, scaled_w)
        scaled_h = max(1, scaled_h)

        img_resized = img.resize((scaled_w, scaled_h), Image.Resampling.NEAREST)
        img_rgb = img_resized.convert("RGB")
        pix = img_rgb.load()

        try:
            if self.font_path:
                font = ImageFont.truetype(self.font_path, self.font_size)
            else:
                font = ImageFont.load_default()
        except (IOError, OSError):
            font = ImageFont.load_default()

        out_w = self.char_width * scaled_w
        out_h = self.char_height * scaled_h
        bg_color = self.background
        if bg_color.startswith("#") and len(bg_color) == 7:
            bg = tuple(int(bg_color[i:i+2], 16) for i in (1, 3, 5))
        elif bg_color == "black":
            bg = (0, 0, 0)
        elif bg_color == "white":
            bg = (255, 255, 255)
        else:
            bg = (0, 0, 0)

        output = Image.new("RGB", (out_w, out_h), color=bg)
        draw = ImageDraw.Draw(output)

        ascii_string = ""
        for i in range(scaled_h):
            for j in range(scaled_w):
                r, g, b = pix[j, i]
                r, g, b = self._apply_rgb_cap(r, g, b)
                gray = int(r / 3 + g / 3 + b / 3)
                char = self._get_char(gray, shift)
                draw.text((j * self.char_width, i * self.char_height), char, font=font, fill=(r, g, b))
                ascii_string += char
            ascii_string += "\n"

        if self.saturation != 1.0:
            output = ImageEnhance.Color(output).enhance(self.saturation)
        output = ImageEnhance.Brightness(output).enhance(self.brightness)

        return output, ascii_string

    def image_to_html(self, img, font_size=8):
        w, h = img.size
        aspect_ratio = 0.55
        new_h = max(1, int((h / w) * self.width * aspect_ratio))
        img_rgb = img.resize((self.width, new_h)).convert("RGB")

        bg = self.background
        if not bg.startswith("#"):
            bg = "#0a0a0a"

        html_parts = [
            '<!DOCTYPE html><html><head><style>',
            f'body{{background:{bg};margin:0;display:flex;justify-content:center;align-items:center;min-height:100vh;}}',
            f'pre{{font-family:"Courier New",monospace;font-size:{font_size}px;line-height:{font_size}px;letter-spacing:0;}}',
            '</style></head><body><pre>'
        ]

        for y in range(new_h):
            for x in range(self.width):
                r, g, b = img_rgb.getpixel((x, y))
                r, g, b = self._apply_rgb_cap(r, g, b)
                bright = 0.2126 * r + 0.7152 * g + 0.0722 * b
                char = self._get_char(bright)
                html_parts.append(f'<span style="color:rgb({r},{g},{b})">{char}</span>')
            html_parts.append("\n")

        html_parts.append("</pre></body></html>")
        return "".join(html_parts)

    def text_to_ascii(self, text, font="slant"):
        try:
            return pyfiglet.figlet_format(text, font=font)
        except pyfiglet.FontNotFound:
            print(f"Font '{font}' not found, falling back to 'slant'")
            return pyfiglet.figlet_format(text, font="slant")

    @staticmethod
    def list_fonts():
        return sorted(pyfiglet.FigletFont.getFonts())


def apply_color_theme(text, theme="cyan"):
    color_fn = COLOR_THEMES.get(theme, COLOR_THEMES["none"])
    lines = text.split("\n")
    return "\n".join(f"{color_fn(i, len(lines))}{line}\033[0m" for i, line in enumerate(lines))


def parse_color_arg(value):
    if value.startswith('#'):
        return value
    if value.lower() in ['black', 'white', 'gray']:
        return value.lower()
    return 'black'


def parse_color(value):
    if not value:
        return (255, 255, 255)
    parts = [int(x) for x in value.split(",")]
    return tuple(parts) if len(parts) == 3 else (255, 255, 255)


def process_image(input_path, args):
    img = Image.open(input_path)
    gen = ASCIIArtGenerator(
        char_set=args.char_set,
        custom_chars=args.custom_chars,
        width=args.width,
        color=args.color,
        contrast=args.contrast,
        brightness=args.brightness,
        saturation=args.saturation,
        invert=args.invert,
        rgb_cap=parse_color(args.rgb_cap),
        char_width=args.char_width,
        char_height=args.char_height,
        scale_factor=args.scale_factor,
        font_path=args.custom_font,
        font_size=args.char_size,
        background=parse_color_arg(args.bg_color),
    )

    ext = Path(args.output).suffix.lower() if args.output else ""

    if ext == ".html":
        html = gen.image_to_html(img, font_size=args.font_size)
        with open(args.output, "w") as f:
            f.write(html)
        print(f"HTML saved to {args.output}")
        return

    if ext in (".png", ".jpg", ".jpeg", ".bmp"):
        rendered, ascii_text = gen.image_to_rendered(img)
        rendered.save(args.output)
        print(f"Rendered image saved to {args.output}")
        if args.save_ascii:
            ascii_path = str(Path(args.output).with_suffix(".txt"))
            with open(ascii_path, "w") as f:
                f.write(ascii_text)
            print(f"ASCII text saved to {ascii_path}")
        return

    if args.animate:
        print("Press Ctrl+C to stop...")
        frame = 0
        try:
            while True:
                ascii_art = gen.image_to_ascii(img, shift=frame)
                banner = ""
                if args.label:
                    banner_text = gen.text_to_ascii(args.label, font=args.font)
                    banner = "\n" + apply_color_theme(banner_text, args.theme)
                os.system('clear')
                print(ascii_art + banner)
                time.sleep(args.fps)
                frame += 1
        except KeyboardInterrupt:
            print("\nStopped.")
    else:
        ascii_art = gen.image_to_ascii(img)
        if args.label:
            banner_text = gen.text_to_ascii(args.label, font=args.font)
            ascii_art += "\n" + apply_color_theme(banner_text, args.theme)

        if args.output:
            with open(args.output, "w") as f:
                f.write(ascii_art)
            print(f"Saved to {args.output}")
        else:
            print(ascii_art)

        if args.save_ascii:
            ascii_path = str(Path(args.output or "ascii_output").with_suffix(".txt"))
            with open(ascii_path, "w") as f:
                f.write(ascii_art)
            print(f"ASCII text saved to {ascii_path}")


def process_folder(folder_path, args):
    patterns = ["*.png", "*.jpg", "*.jpeg", "*.bmp", "*.webp", "*.tiff", "*.tif"]
    files = []
    for pat in patterns:
        files.extend(glob.glob(os.path.join(folder_path, pat)))
        files.extend(glob.glob(os.path.join(folder_path, pat.upper())))

    if not files:
        print(f"No images found in {folder_path}")
        return

    files.sort()
    print(f"Found {len(files)} images in {folder_path}")

    output_dir = args.output or os.path.join(folder_path, "ascii_output")
    os.makedirs(output_dir, exist_ok=True)

    gen = ASCIIArtGenerator(
        char_set=args.char_set,
        custom_chars=args.custom_chars,
        width=args.width,
        color=args.color,
        contrast=args.contrast,
        brightness=args.brightness,
        saturation=args.saturation,
        invert=args.invert,
        rgb_cap=parse_color(args.rgb_cap),
        char_width=args.char_width,
        char_height=args.char_height,
        scale_factor=args.scale_factor,
        font_path=args.custom_font,
        font_size=args.char_size,
        background=parse_color_arg(args.bg_color),
    )

    for i, fpath in enumerate(files):
        fname = Path(fpath).stem
        print(f"[{i+1}/{len(files)}] Processing {Path(fpath).name}...")
        try:
            img = Image.open(fpath)
            rendered, ascii_text = gen.image_to_rendered(img)
            out_ext = args.format or "png"
            rendered.save(os.path.join(output_dir, f"{fname}_ascii.{out_ext}"))
            with open(os.path.join(output_dir, f"{fname}_ascii.txt"), "w") as f:
                f.write(ascii_text)
        except Exception as e:
            print(f"  Error: {e}")

    print(f"\nBatch complete. {len(files)} files saved to {output_dir}")


def process_gif(input_path, args):
    img = Image.open(input_path)
    gen = ASCIIArtGenerator(
        char_set=args.char_set,
        custom_chars=args.custom_chars,
        width=args.width,
        color=args.color,
        contrast=args.contrast,
        brightness=args.brightness,
        saturation=args.saturation,
        invert=args.invert,
        rgb_cap=parse_color(args.rgb_cap),
        char_width=args.char_width,
        char_height=args.char_height,
        scale_factor=args.scale_factor,
        font_path=args.custom_font,
        font_size=args.char_size,
        background=parse_color_arg(args.bg_color),
    )

    if args.output and Path(args.output).suffix.lower() in (".png", ".jpg", ".jpeg", ".bmp"):
        frames = []
        all_ascii = ""
        for i, frame in enumerate(ImageSequence.Iterator(img)):
            rendered, ascii_text = gen.image_to_rendered(frame, shift=i)
            frames.append(rendered)
            all_ascii += f"--- Frame {i} ---\n{ascii_text}\n\n"

        ext = Path(args.output).suffix.lower()
        if ext == ".gif":
            out_path = str(Path(args.output).with_suffix(".gif"))
            frames[0].save(out_path, save_all=True, append_images=frames[1:], duration=img.info.get("duration", 100), loop=0)
            print(f"Animated GIF saved to {out_path}")
        else:
            for i, fr in enumerate(frames):
                fr.save(str(Path(args.output).parent / f"{Path(args.output).stem}_frame{i}{Path(args.output).suffix}"))
            print(f"Saved {len(frames)} frames")

        if args.save_ascii:
            txt_path = str(Path(args.output).with_suffix(".txt"))
            with open(txt_path, "w") as f:
                f.write(all_ascii)
        return

    duration = img.info.get("duration", 100) / 1000.0
    fps = 1.0 / duration if duration > 0 else (1.0 / args.fps)
    frame_count = 0

    print("Press Ctrl+C to stop...")
    try:
        while True:
            for frame in ImageSequence.Iterator(img):
                ascii_art = gen.image_to_ascii(frame, shift=frame_count)
                os.system('clear')
                print(ascii_art)
                time.sleep(1.0 / fps)
                frame_count += 1
    except KeyboardInterrupt:
        print("\nStopped.")


def process_video(input_path, args):
    try:
        import cv2
    except ImportError:
        print("Installing opencv-python-headless...")
        os.system(f"{sys.executable} -m pip install opencv-python-headless -q")
        import cv2

    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        print(f"Error: Cannot open video {input_path}")
        return

    gen = ASCIIArtGenerator(
        char_set=args.char_set,
        custom_chars=args.custom_chars,
        width=args.width,
        color=args.color,
        contrast=args.contrast,
        brightness=args.brightness,
        saturation=args.saturation,
        invert=args.invert,
        rgb_cap=parse_color(args.rgb_cap),
        char_width=args.char_width,
        char_height=args.char_height,
        scale_factor=args.scale_factor,
        font_path=args.custom_font,
        font_size=args.char_size,
        background=parse_color_arg(args.bg_color),
    )

    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    frame_delay = 1.0 / fps
    frame_count = 0

    print("Press Ctrl+C to stop...")
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(frame_rgb)
            ascii_art = gen.image_to_ascii(img, shift=frame_count)
            os.system('clear')
            print(ascii_art)
            time.sleep(frame_delay)
            frame_count += 1
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        cap.release()


def text_only(args):
    gen = ASCIIArtGenerator()
    banner = gen.text_to_ascii(args.text, font=args.font)
    print(apply_color_theme(banner, args.theme))


def main():
    parser = argparse.ArgumentParser(
        description="pyascii-maker",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  pyascii-maker image.jpg                                    Convert image to ASCII
  pyascii-maker image.jpg -w 120 --animate                   Animated shimmer
  pyascii-maker image.jpg -c blocks --invert                 Block chars, inverted
  pyascii-maker image.jpg -o output.html                     Export to HTML
  pyascii-maker image.jpg -o output.png --rendered           Render ASCII to image
  pyascii-maker image.jpg --rendered -o out.jpg --bg white   White background render
  pyascii-maker image.jpg --rgb-cap 100,200,255              Limit RGB channels
  pyascii-maker image.jpg --custom-chars "░▒▓█ "             Custom character set
  pyascii-maker image.jpg --custom-font /path/to/font.ttf    Custom TTF font
  pyascii-maker image.jpg --saturation 2.0 --brightness 1.2  Enhance colors
  pyascii-maker animation.gif                                Animate GIF
  pyascii-maker video.mp4                                    Animate video
  pyascii-maker --text "HELLO" -f doom                       Text-only ASCII
  pyascii-maker --list-fonts                                 List pyfiglet fonts
  pyascii-maker --folder ./images -o ./out                   Batch process folder
        """,
    )

    parser.add_argument("input", nargs="?", help="Input file (image, GIF, or video)")
    parser.add_argument("-w", "--width", type=int, default=80, help="Output width in characters (default: 80)")
    parser.add_argument("-c", "--char-set", default="standard", choices=list(CHAR_SETS.keys()),
                        help="Character set style (default: standard)")
    parser.add_argument("--custom-chars", help="Custom character string (overrides --char-set)")
    parser.add_argument("--color", action="store_true", default=True, help="Enable color output (default)")
    parser.add_argument("--no-color", action="store_true", help="Disable color output")
    parser.add_argument("--contrast", type=float, default=1.0, help="Contrast multiplier (default: 1.0)")
    parser.add_argument("--brightness", type=float, default=1.0, help="Brightness multiplier (default: 1.0)")
    parser.add_argument("--saturation", type=float, default=1.0, help="Saturation multiplier for rendered images (default: 1.0)")
    parser.add_argument("--invert", action="store_true", help="Invert brightness mapping")
    parser.add_argument("--rgb-cap", help="Cap RGB channels as 'R,G,B' (e.g. '100,200,255')")
    parser.add_argument("--char-size", type=int, default=15, help="Font size for rendered image (default: 15)")
    parser.add_argument("--char-width", type=int, default=10, help="Pixel width per character in rendered image (default: 10)")
    parser.add_argument("--char-height", type=int, default=18, help="Pixel height per character in rendered image (default: 18)")
    parser.add_argument("--scale-factor", type=float, default=0.09, help="Downscale factor for rendered image (default: 0.09)")
    parser.add_argument("--custom-font", help="Path to custom .ttf/.otf font for rendered images")
    parser.add_argument("--bg-color", default="black", help="Background color for rendered images (default: black, supports '#RRGGBB')")
    parser.add_argument("--rendered", action="store_true", help="Render ASCII art as an image file (PNG/JPG/BMP)")
    parser.add_argument("-o", "--output", help="Output file path (.html, .png, .jpg, .bmp, .txt)")
    parser.add_argument("--format", choices=["png", "jpg", "bmp"], help="Output format for batch processing")
    parser.add_argument("--save-ascii", action="store_true", help="Also save raw ASCII text alongside rendered image")
    parser.add_argument("--animate", action="store_true", help="Animate with shimmer effect")
    parser.add_argument("--fps", type=float, default=0.08, help="Frame delay in seconds for animation (default: 0.08)")
    parser.add_argument("--label", help="Add ASCII text label/banner")
    parser.add_argument("--font", "-f", default="slant", help="Pyfiglet font for text/banner (default: slant)")
    parser.add_argument("--theme", default="cyan", choices=list(COLOR_THEMES.keys()),
                        help="Color theme for text banners (default: cyan)")
    parser.add_argument("--font-size", type=int, default=8, help="Font size for HTML export (default: 8)")
    parser.add_argument("--text", help="Generate ASCII art from text only (no image needed)")
    parser.add_argument("--list-fonts", action="store_true", help="List all available pyfiglet fonts")
    parser.add_argument("--folder", help="Process all images in a folder (batch mode)")

    args = parser.parse_args()

    if args.no_color:
        args.color = False

    if args.list_fonts:
        fonts = ASCIIArtGenerator.list_fonts()
        print(f"Available fonts ({len(fonts)} total):\n")
        print(", ".join(fonts))
        return

    if args.text:
        text_only(args)
        return

    if args.folder:
        process_folder(args.folder, args)
        return

    if not args.input:
        parser.print_help()
        sys.exit(1)

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: File '{args.input}' not found")
        sys.exit(1)

    suffix = input_path.suffix.lower()

    if suffix in (".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tiff", ".tif"):
        process_image(input_path, args)
    elif suffix == ".gif":
        process_gif(input_path, args)
    elif suffix in (".mp4", ".avi", ".mov", ".mkv", ".webm"):
        process_video(input_path, args)
    else:
        print(f"Error: Unsupported file format '{suffix}'")
        print("Supported: images (jpg, png, bmp, webp, tiff), GIFs, videos (mp4, avi, mov, mkv, webm)")
        sys.exit(1)


if __name__ == "__main__":
    main()
