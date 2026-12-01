# Web handwriting — raw OCR record / 网络手写图片识别记录

Three handwriting images casually selected from public Wikimedia Commons file pages, rather than an OCR dataset. Selection was made before inference; this is not statistical random sampling. No claim is made about whether any image appeared in the model’s training data.

The text below is the actual, uncorrected output of the installed `microsoft/trocr-small-handwritten` model. No reference transcription or accuracy assessment is included; compare the images yourself.

**Input handling:** manually crop individual lines, convert to RGB, then run OCR once per crop. No contrast enhancement, thresholding or spelling correction. Each exact input crop is shown below. Multi-line text blocks simply join the per-crop outputs with newlines.

## Picture 1 — Cursive word on white paper

[Source page](https://commons.wikimedia.org/wiki/File:Hello_handwriting_sample.JPG) · Author: Tstilz · [Public domain](https://commons.wikimedia.org/wiki/File:Hello_handwriting_sample.JPG)

**Original image**

![Picture 1, original](images/picture_1_original.jpg)

**OCR output — unchanged**

```text
ifello
```

<details>
<summary>Exact line crops and individual OCR outputs</summary>

### Line 1

![Picture 1, line 1 OCR input](images/picture_1_line_1.png)

```text
ifello
```

Recognition time: 0.49 s. Crop box: `(75, 100, 755, 405)` (left, top, right, bottom pixels).

</details>

## Picture 2 — Photographed note on graph paper

[Source page](https://commons.wikimedia.org/wiki/File:Image_handwriting_english.jpg) · Author: Nelvemon · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

**Original image**

![Picture 2, original](images/picture_2_original.jpg)

**OCR output — unchanged**

```text
This is a text to handwritten
recognition for Tasin-O.
```

<details>
<summary>Exact line crops and individual OCR outputs</summary>

### Line 1

![Picture 2, line 1 OCR input](images/picture_2_line_1.png)

```text
This is a text to handwritten
```

Recognition time: 0.11 s. Crop box: `(60, 900, 3264, 1285)` (left, top, right, bottom pixels).

### Line 2

![Picture 2, line 2 OCR input](images/picture_2_line_2.png)

```text
recognition for Tasin-O.
```

Recognition time: 0.13 s. Crop box: `(60, 1230, 2700, 1640)` (left, top, right, bottom pixels).

</details>

## Picture 3 — Blue and red handwriting on yellow paper

[Source page](https://commons.wikimedia.org/wiki/File:Handwriting.png) · Author: Max Naylor · [Public domain](https://commons.wikimedia.org/wiki/File:Handwriting.png)

**Original image**

![Picture 3, original](images/picture_3_original.png)

**OCR output — unchanged**

```text
What links here may be said that it lacks sufficient in the source of unclear that the subject of the foreign government
http www www_cc_ccs_333_333_0_1_1_0_0_0______________________________________________________________________________________________________________________________________________________________________________________________________________
References and other factors were also
displaystyle 3_ 2 2 1 1 1 2 2 2 2 2 2 2 2 2 2 0 1 1 1 1
100 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000
PROPERMATIONAL
References
```

<details>
<summary>Exact line crops and individual OCR outputs</summary>

### Line 1

![Picture 3, line 1 OCR input](images/picture_3_line_1.png)

```text
What links here may be said that it lacks sufficient in the source of unclear that the subject of the foreign government
```

Recognition time: 0.25 s. Crop box: `(40, 35, 640, 112)` (left, top, right, bottom pixels).

### Line 2

![Picture 3, line 2 OCR input](images/picture_3_line_2.png)

```text
http www www_cc_ccs_333_333_0_1_1_0_0_0______________________________________________________________________________________________________________________________________________________________________________________________________________
```

Recognition time: 2.56 s. Crop box: `(65, 110, 610, 182)` (left, top, right, bottom pixels).

Generation hit the token limit; this output may be truncated.

### Line 3

![Picture 3, line 3 OCR input](images/picture_3_line_3.png)

```text
References and other factors were also
```

Recognition time: 0.18 s. Crop box: `(240, 178, 385, 239)` (left, top, right, bottom pixels).

### Line 4

![Picture 3, line 4 OCR input](images/picture_3_line_4.png)

```text
displaystyle 3_ 2 2 1 1 1 2 2 2 2 2 2 2 2 2 2 0 1 1 1 1
```

Recognition time: 0.37 s. Crop box: `(125, 245, 495, 318)` (left, top, right, bottom pixels).

### Line 5

![Picture 3, line 5 OCR input](images/picture_3_line_5.png)

```text
100 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000 000
```

Recognition time: 2.13 s. Crop box: `(35, 350, 605, 413)` (left, top, right, bottom pixels).

Generation hit the token limit; this output may be truncated.

### Line 6

![Picture 3, line 6 OCR input](images/picture_3_line_6.png)

```text
PROPERMATIONAL
```

Recognition time: 0.18 s. Crop box: `(35, 414, 670, 484)` (left, top, right, bottom pixels).

### Line 7

![Picture 3, line 7 OCR input](images/picture_3_line_7.png)

```text
References
```

Recognition time: 0.16 s. Crop box: `(170, 490, 515, 555)` (left, top, right, bottom pixels).

</details>

## Record details

- Device: this laptop’s CPU; greedy decoding; maximum 128 new tokens per crop.
- Original downloads are retained in `images/`; crops are PNGs. Picture 2 crops are adaptations under CC BY-SA 4.0, credited to Nelvemon; the other source images are public domain.
- Raw predictions, crop coordinates, source links, model revision and timings are in `results.json`.
- These results are separate from the earlier dataset comparison and the app’s saved trials.

To repeat from `FinalProject` (overwrites this record and its results):

```sh
HF_HUB_OFFLINE=1 .venv/bin/python web_handwriting_trial/run_ocr.py
```
