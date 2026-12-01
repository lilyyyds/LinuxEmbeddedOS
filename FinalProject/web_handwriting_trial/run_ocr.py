"""Run the existing local TrOCR on three casually selected web images."""
from pathlib import Path
import json
import sys
from PIL import Image

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from ocr import Recognizer, prepare

SAMPLES = [
    dict(id=1, title='Cursive word on white paper', file='images/picture_1_original.jpg',
         source='https://commons.wikimedia.org/wiki/File:Hello_handwriting_sample.JPG',
         author='Tstilz', license='Public domain', license_url='https://commons.wikimedia.org/wiki/File:Hello_handwriting_sample.JPG',
         boxes=[(75,100,755,405)]),
    dict(id=2, title='Photographed note on graph paper', file='images/picture_2_original.jpg',
         source='https://commons.wikimedia.org/wiki/File:Image_handwriting_english.jpg',
         author='Nelvemon', license='CC BY-SA 4.0', license_url='https://creativecommons.org/licenses/by-sa/4.0/',
         boxes=[(60,900,3264,1285),(60,1230,2700,1640)]),
    dict(id=3, title='Blue and red handwriting on yellow paper', file='images/picture_3_original.png',
         source='https://commons.wikimedia.org/wiki/File:Handwriting.png',
         author='Max Naylor', license='Public domain', license_url='https://commons.wikimedia.org/wiki/File:Handwriting.png',
         boxes=[(40,35,640,112),(65,110,610,182),(240,178,385,239),(125,245,495,318),
                (35,350,605,413),(35,414,670,484),(170,490,515,555)]),
]


def main():
    model = Recognizer('cpu')
    records = []
    report = ['# Web handwriting — raw OCR record / 网络手写图片识别记录', '',
              'Three handwriting images casually selected from public Wikimedia Commons file pages, rather than an OCR dataset. Selection was made before inference; this is not statistical random sampling. No claim is made about whether any image appeared in the model’s training data.', '',
              'The text below is the actual, uncorrected output of the installed `microsoft/trocr-small-handwritten` model. No reference transcription or accuracy assessment is included; compare the images yourself.', '',
              '**Input handling:** manually crop individual lines, convert to RGB, then run OCR once per crop. No contrast enhancement, thresholding or spelling correction. Each exact input crop is shown below. Multi-line text blocks simply join the per-crop outputs with newlines.', '']
    for sample in SAMPLES:
        original=Image.open(ROOT/sample['file'])
        image=prepare(original)
        record=dict(sample,original_size=list(image.size),lines=[])
        for n,box in enumerate(sample['boxes'],1):
            cropped=prepare(image,box=box)
            file=f"images/picture_{sample['id']}_line_{n}.png"
            cropped.save(ROOT/file)
            output=model.recognize(cropped)
            record['lines'].append(dict(line=n,file=file,box=box,**output))
        record['combined_output']='\n'.join(r['prediction'] for r in record['lines'])
        records.append(record)
        i=sample['id']
        report += [f"## Picture {i} — {sample['title']}", '',
                   f"[Source page]({sample['source']}) · Author: {sample['author']} · [{sample['license']}]({sample['license_url']})", '',
                   '**Original image**', '',f"![Picture {i}, original]({sample['file']})", '',
                   '**OCR output — unchanged**', '', '```text',record['combined_output'],'```', '',
                   '<details>', '<summary>Exact line crops and individual OCR outputs</summary>', '']
        for line in record['lines']:
            report += [f"### Line {line['line']}", '',
                       f"![Picture {i}, line {line['line']} OCR input]({line['file']})", '',
                       '```text',line['prediction'],'```','',
                       f"Recognition time: {line['seconds']:.2f} s. Crop box: `{line['box']}` (left, top, right, bottom pixels).",'']
            if line['token_limit_reached']:
                report += ['Generation hit the token limit; this output may be truncated.','']
        report += ['</details>','']
    report += ['## Record details', '',
               '- Device: this laptop’s CPU; greedy decoding; maximum 128 new tokens per crop.',
               '- Original downloads are retained in `images/`; crops are PNGs. Picture 2 crops are adaptations under CC BY-SA 4.0, credited to Nelvemon; the other source images are public domain.',
               '- Raw predictions, crop coordinates, source links, model revision and timings are in `results.json`.',
               '- These results are separate from the earlier dataset comparison and the app’s saved trials.', '',
               'To repeat from `FinalProject` (overwrites this record and its results):', '', '```sh',
               'HF_HUB_OFFLINE=1 .venv/bin/python web_handwriting_trial/run_ocr.py', '```','']
    (ROOT/'OCR_RECORD.md').write_text('\n'.join(report),encoding='utf-8')
    (ROOT/'results.json').write_text(json.dumps(dict(model_load_seconds=model.load_seconds,samples=records),indent=2),encoding='utf-8')
    for r in records:
        print(f"Picture {r['id']}:\n{r['combined_output']}\n")


if __name__=='__main__':
    main()
