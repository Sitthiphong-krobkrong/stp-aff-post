"""ต่อ Reel ม่านดาว: ช่วงต้น (ห้องหม่น) จากคลิปแรก + คลิปไฟติดใหม่ ตัดตรง + ข้อความ (ไม่มีเพลง)
usage: python3 scripts/reel_stitch.py clip1.mp4 clip2.mp4 out.mp4 [clip2_start_sec] [slow_factor]"""
import subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont
c1, c2, out = sys.argv[1:4]
s2 = sys.argv[4] if len(sys.argv) > 4 else "0"
W, H = 720, 1280
font = ImageFont.truetype(str(Path(__file__).resolve().parent.parent / "assets/fonts/Mali-Italic.ttf"), 50)  # ฟอนต์เดียวกับ callout รูป (overlay.py)
tmp = Path(tempfile.mkdtemp())
def card(lines, name):
    # สไตล์เดียวกับ callout รูป: Mali-Italic ขาว + เงาดำ blur
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    fg = Image.new("RGBA", (W, H), (0, 0, 0, 0)); fd = ImageDraw.Draw(fg)
    y = 150
    for ln in lines:
        w = fd.textlength(ln, font=font); x = (W - w) / 2
        sd.text((x + 1, y + 2), ln, fill=(0, 0, 0, 255), font=font, stroke_width=2)
        fd.text((x, y), ln, fill=(255, 255, 255, 255), font=font)
        y += 74
    sh = sh.filter(ImageFilter.GaussianBlur(2.5))
    im = Image.alpha_composite(sh, fg)
    p = tmp / name; im.save(p); return str(p)
t1 = card(["ห้องหม่นๆ ตอนค่ำ", "ไม่มีบรรยากาศเลย"], "t1.png")
t2 = card(["เลยลองแขวนไฟ LED", "ม่านรูปดาว 3 เมตร"], "t2.png")
SLOW = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0   # 1.25 = ช้าลง 20% (ยืดความยาว)
L1 = 3.5 * SLOW
fc = (f"[0:v]trim=0:3.5,setpts={SLOW}*(PTS-STARTPTS),scale={W}:{H},fps=24[a];"
      f"[1:v]trim=start={s2},setpts={SLOW}*(PTS-STARTPTS),scale={W}:{H},fps=24[b];"
      f"[a][b]concat=n=2:v=1:a=0[v];"
      f"[v][2:v]overlay=0:0:enable='between(t,0.3,{L1-0.3})'[v1];"
      f"[v1][3:v]overlay=0:0:enable='gte(t,{L1+0.3})'[o]")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", c1, "-i", c2, "-i", t1, "-i", t2,
                "-filter_complex", fc, "-map", "[o]", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-crf", "20", "-an", out], check=True)
print("saved", out)
