"""Generate printable ArUco SVG sheets with explicit physical dimensions."""
import argparse
import json
from pathlib import Path
import cv2
from zymyr.vision import generate_marker


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--map",default="config/markers.json")
    parser.add_argument("--output",default="artifacts/markers")
    args=parser.parse_args()
    output=Path(args.output);output.mkdir(parents=True,exist_ok=True)
    dictionary=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    for marker in json.loads(Path(args.map).read_text())["markers"]:
        pixels=generate_marker(dictionary,marker["id"],6)
        size=marker["size"]*1000
        # One-cell white margin on each side; map size excludes the margin.
        outer=size*8/6
        items=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{outer}mm" height="{outer}mm" viewBox="0 0 8 8">',
               '<rect width="8" height="8" fill="white"/>']
        for row in range(6):
            for col in range(6):
                if pixels[row,col]==0:items.append(f'<rect x="{col+1}" y="{row+1}" width="1" height="1" fill="black"/>')
        items.append('</svg>')
        (output/f'marker-{marker["id"]}.svg').write_text(''.join(items))
    (output/'PRINTING.txt').write_text('Print at 100% scale. The black marker side must equal the map size; measure with a ruler. A 300 mm marker with margins needs a sheet larger than A4. / Печать 100%, проверьте размер линейкой. / 100% масштабта басып, өлшемді сызғышпен тексеріңіз.\n')

if __name__=="__main__":main()
