"""Render faceplate.svg and overlay the CUT geometry on the scan composite."""
import cv2
import numpy as np
import pymupdf

d = pymupdf.open("out/faceplate.svg")
pdf = pymupdf.open("pdf", d.convert_to_pdf())
pg = pdf[0]
pix = pg.get_pixmap(dpi=254)                      # 10 px/mm
img = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3]
cv2.imwrite("out/faceplate_render.png",
            cv2.cvtColor(img, cv2.COLOR_RGB2BGR))

H, W = img.shape[:2]
comp = cv2.imread("out/composite_raw.png", 0)
crop = comp[218:218 + H, 0:W]
if crop.shape[0] < H:
    crop = np.vstack([crop, np.zeros((H - crop.shape[0], W), np.uint8)])
vis = cv2.cvtColor((crop * 0.8).astype(np.uint8), cv2.COLOR_GRAY2BGR)
red = (img[:, :, 0] > 120) & (img[:, :, 1] < 120) & (img[:, :, 2] < 120)
red = cv2.dilate(red.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
vis[red] = (0, 255, 255)
cv2.imwrite("out/verify_overlay.png",
            cv2.resize(vis, (760, 1080), interpolation=cv2.INTER_AREA))

# quantitative: every CUT contour centre should sit on a bright (open) pixel
print("render %dx%d px  (%.2f x %.2f mm)" % (W, H, W / 10, H / 10))
print("wrote out/faceplate_render.png, out/verify_overlay.png")
