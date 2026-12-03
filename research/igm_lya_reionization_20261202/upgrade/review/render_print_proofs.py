"""Rasterize the delivered vector PDFs for reduced-width grayscale review."""
from pathlib import Path
import argparse
import fitz

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files",type=Path,nargs="+")
    parser.add_argument("--width",type=int,default=620)
    parser.add_argument("--output",type=Path,required=True)
    options=parser.parse_args()
    options.output.mkdir(exist_ok=True,parents=True)
    for path in options.files:
        with fitz.open(path) as doc:
            for index,page in enumerate(doc):
                factor=options.width/page.rect.width
                gray=page.get_pixmap(matrix=fitz.Matrix(factor,factor),colorspace=fitz.csGRAY)
                gray.save(str(options.output/f"{path.stem}_{index+1:02}_gray.png"))
if __name__=="__main__": main()
