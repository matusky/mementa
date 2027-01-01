# Who made what, and what you may do with it

**Mementa itself has the MIT license. It covers the code and our words, not the photographs, the film and the two old texts of the sample.** ([LICENSE](LICENSE)). It is so short that a family, or their AI, can read it and know at once that they may use, change and pass on everything.

| Part | Where | From | License |
|---|---|---|---|
| All code and pages, all words | `mementa.py`, `mementa/`, `page/`, `START.md`, `docs/`, `tests/` | made for Mementa | MIT |
| Schibsted Grotesk | `mementa/web/fonts/schibsted.woff2` (made smaller: Latin letters only) | The Schibsted Grotesk Project Authors | SIL Open Font License 1.1, `OFL-schibsted.txt` beside it |
| The land on the map | `mementa/web/map.js` | Natural Earth, made simpler | public domain |
| The sample: the words in `example/said/` and the tree | `example/` | written for Mementa, with the facts of the sources that are named there | MIT |
| The sample: photographs, film, two old texts | `example/` | the lists below | no known restrictions, or public domain |
| The made-up family: its words | `example/two-sides/` | written for Mementa | MIT |
| The made-up family: photographs | `example/two-sides/photos/` | Wikimedia Commons, each one listed in [PICTURES.md](example/two-sides/PICTURES.md) | public domain, CC0, or no known restrictions |

Not inside, and only used when they are on the computer already: Python (PSF license), SQLite (public domain, comes with Python), ImageMagick (its own free license), ffmpeg (LGPL or GPL), `sips` (part of macOS).

## Bigger tools, not inside

`mementa.py tools get <name>` loads these from their makers after a person's yes. Each stays under its own license; we hand none of them out. Looked at on 27 December 2026; `where` on 29 December; `papers` and `sexual` on 1 January 2027.

| Tool | Parts | License |
|---|---|---|
| `faces` | [YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet); [SFace](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface); OpenCV | MIT; Apache 2.0; Apache 2.0. What they learned from: `docs/FACES.md` |
| `papers` | [PP-OCRv3](https://github.com/opencv/opencv_zoo/tree/main/models/text_detection_ppocr), the text finder; OpenCV; Apple Vision on a Mac | Apache 2.0; Apache 2.0; part of macOS. What it learned from: `docs/NEW.md` |
| `sexual` | [image-safety-classifier-s](https://huggingface.co/OwenElliott/image-safety-classifier-s), made from [SwiftFormer](https://huggingface.co/timm/swiftformer_s.dist_in1k); [ONNX Runtime](https://github.com/microsoft/onnxruntime); OpenCV | MIT, the weights too; Apache 2.0; MIT; Apache 2.0. What it learned from, and what it is not made for: `docs/NEW.md` |
| `speech` | [faster-whisper](https://github.com/SYSTRAN/faster-whisper); [Whisper small](https://huggingface.co/Systran/faster-whisper-small) | MIT; MIT |
| `reading` | Apple Vision, or [Tesseract](https://github.com/tesseract-ocr/tesseract) | part of macOS; Apache 2.0 |
| `animals` | Apple Vision | part of macOS |
| `film` | [FFmpeg](https://ffmpeg.org/legal.html), when it is not here already through [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) | LGPL or GPL; BSD 2 |
| `repair` | [OpenCV](https://github.com/opencv/opencv) | Apache 2.0 |
| `scratches` | [LaMa](https://github.com/advimman/lama), as [the OpenCV Zoo gives it](https://github.com/opencv/opencv_zoo/tree/main/models/inpainting_lama) | Apache 2.0 |
| `portraits` | [GFPGAN](https://github.com/TencentARC/GFPGAN); PyTorch; [spandrel](https://github.com/chaiNNer-org/spandrel) | Apache 2.0 **with parts for non-commercial use only** (StyleGAN2 from NVIDIA, DFDNet CC BY-NC-SA 4.0); BSD 3; MIT |
| `color` | [DDColor](https://github.com/piddnad/DDColor); PyTorch; spandrel and its extra architectures | Apache 2.0; BSD 3; MIT. The extra package also holds code for other models, some under non-commercial licenses; Mementa loads only DDColor with it |
| `where` | [ALIKED](https://github.com/Shiaoming/ALIKED); [LightGlue](https://github.com/cvg/LightGlue); [Kornia](https://github.com/kornia/kornia); PyTorch; Pillow; NumPy; [COLMAP](https://github.com/colmap/colmap) as the ready-made package [pycolmap](https://pypi.org/project/pycolmap/) | BSD 3; Apache 2.0; Apache 2.0; BSD 3; MIT-CMU; BSD 3; BSD 3, **with GPL parts** (SuiteSparse, GPL 2 or later). ALIKED and LightGlue learned from [MegaDepth](https://www.cs.cornell.edu/projects/megadepth/), photos of tourists from the internet |

Looked at and not used: CodeFormer and the face models of InsightFace (not for commercial use); [AuraFace](https://huggingface.co/fal/AuraFace-v1) (Apache 2.0, about 260 MB; not tried). For marks on photos: [NudeNet](https://github.com/notAI-tech/NudeNet) (AGPL). For `where`: Depth Anything 3 Large, the plain weights of MapAnything, SuperGlue and MASt3R (not for commercial use, or not settled).

**COLMAP and the GPL.** The package pycolmap says BSD, but GPL parts are inside. Mementa hands out no part of it. The person's own computer loads it from PyPI after a yes, and only one small program uses it, `helpers/where_solve.py`; the rest of Mementa starts that program and talks with it through files. Whether using it this way touches the license of Mementa's own code is a question for a lawyer. It is **not settled**.

## The photographs of the sample

All 45 are from the Prints and Photographs Division of the Library of Congress. The last column is the library's own rights line, as its record gave it on 27 December 2026. "No known restrictions" is what the library knows; it is not a promise. For Mementa the pictures were made smaller, and nothing else: nothing was cut off, colored or repaired. One picture on mementa.ai (`page/pictures/repair.webp`) shows the repair page with the picture of May 1904, half as it is and half without its spots. Where a page shows only a face, it shows a part of the whole picture, and one press opens all of it.

The library's titles and dates are here as the records give them. The titles in the sample itself are ours.

**Mementa has nothing to do with the Wright family, the Library of Congress or the National Archives, and none of them has looked at or approved the sample.** Somebody who uses a picture for advertising should look at the rights of the people in it for themselves.

| File in `example/photos/` | The library's title and page | Date in the record | Rights in the record |
|---|---|---|---|
| `prints/1874 08396.jpg` | [Orville Wright, about three years old, half-length portrait, in oval, facing front](https://www.loc.gov/item/2003663044/) | 1874 | No known restrictions on publication. |
| `glass plates/no date 00677.jpg` | [Childhood portraits of Wilbur Wright](https://www.loc.gov/item/2001696607/) | [between 1901 and 1928] | No known restrictions. |
| `glass plates/1877 00676.jpg` | [Childhood portrait of Wilbur Wright](https://www.loc.gov/item/2001696606/) | [between 1901 and 1928] | No known restrictions. |
| `glass plates/1897 00537.jpg` | [Wilbur Wright, age 30, seated facing right, half-length side view](https://www.loc.gov/item/2001696432/) | [1897] | No known restrictions. |
| `glass plates/1897 00536.jpg` | [Orville Wright before he grew a mustache, side view facing right, half length](https://www.loc.gov/item/2001696431/) | [1897] | No known restrictions. |
| `glass plates/1897 00540.jpg` | [Wilbur Wright working in the bicycle shop](https://www.loc.gov/item/2001696435/) | [1897] | No known restrictions. |
| `glass plates/1897 00541.jpg` | [Orville Wright and Edwin H. Sines, neighbor and boyhood friend, filing frames in the back of the Wright bicycle shop](https://www.loc.gov/item/2001696436/) | [1897] | No known restrictions. |
| `glass plates/1897 00539.jpg` | [Parlor of the Wright home, 7 Hawthorn Street, Dayton, Ohio, occupied by the Wright family from 1871 through 1879 and October 1885 through April 1914](https://www.loc.gov/item/2001696434/) | [1897] | No known restrictions. |
| `glass plates/1897-1901 00518.jpg` | [Side view of 7 Hawthorn Street, the Wright family home, taken from rear](https://www.loc.gov/item/2001696413/) | [between 1897 and 1901] | No known restrictions. |
| `glass plates/1895-1901 00488.jpg` | [Milton Wright, nephew of Wilbur and Orville, son of Lorin, approximately age nine, [sic], copy photograph](https://www.loc.gov/item/2001696284/) | [between 1895 and 1901] | No known restrictions. |
| `glass plates/1899 00483.jpg` | [Leontine Wright, niece of Wilbur and Orville, daughter of Lorin Wright, age one year](https://www.loc.gov/item/2001696279/) | [1899] | No known restrictions. |
| `glass plates/1899 00474.jpg` | [Ivonette Wright, age three, niece of the Wright brothers, daughter of Lorin Wright](https://www.loc.gov/item/2001696270/) | [1899] | No known restrictions. |
| `glass plates/1899 00517.jpg` | [Katharine Wright lying on the ground, covered by a blanket, her friend Harriet Silliman in a chair nearby, in wooded camp area](https://www.loc.gov/item/2001696412/) | [1899] | No known restrictions. |
| `glass plates/1899-09 00522.jpg` | [Orville Wright and group around a table, looking at photographs, during a party at 7 Hawthorn Street](https://www.loc.gov/item/2001696417/) | [1899 Sept.] | No known restrictions. |
| `glass plates/1900 00470.jpg` | [Katharine Wright and friend Harriet Silliman, half length, smiling and facing each other](https://www.loc.gov/item/2001696268/) | [1900] | No known restrictions. |
| `glass plates/1900 00504.jpg` | [Christmas tree in the Wright home, 7 Hawthorn Street, Dayton, Ohio](https://www.loc.gov/item/2001696299/) | [1900] | No known restrictions. |
| `glass plates/1900-12-27 00495.jpg` | [Group including the Wright brothers](https://www.loc.gov/item/2001696291/) | [1900 Dec. 27] | No known restrictions. |
| `glass plates/1901-01 00481.jpg` | [Reuchlin Wright, brother of Wilbur and Orville, age 40, head and shoulders](https://www.loc.gov/item/2001696277/) | [1901 Jan.] | No known restrictions. |
| `glass plates/1901-01 00477.jpg` | [Mrs. Lorin (Lou) Wright, half length](https://www.loc.gov/item/2001696273/) | [1901 Jan.] | No known restrictions. |
| `glass plates/1901 00471.jpg` | [Lorin Wright, brother of Wilbur and Orville, seated holding his children, Horace, Ivonette, and Leontine](https://www.loc.gov/item/2001696269/) | [1901] | No known restrictions. |
| `glass plates/1901-01 00463.jpg` | [Helen Wright, age 12, niece of the Wright brothers,  daughter of Reuchlin Wright](https://www.loc.gov/item/2001696256/) | [1901 Jan.] | No known restrictions. |
| `glass plates/1901-01 00460.jpg` | [Helen Wright, age 12, niece of the Wright brothers, and Leontine Wright](https://www.loc.gov/item/00653508/) | [1901 Jan.] | No known restrictions. |
| `glass plates/1901-01 00479.jpg` | [Herbert Wright, nephew of Wilbur and Orville, son of Reuchlin Wright, age eight](https://www.loc.gov/item/2001696275/) | [1901 Jan.] | No known restrictions. |
| `glass plates/1901-01 00476.jpg` | [Herbert Wright, age eight, son of Reuchlin Wright, and Milton Wright, age nine, son of Lorin Wright](https://www.loc.gov/item/2001696272/) | [1901 Jan.] | No known restrictions. |
| `glass plates/1901-01 00462.jpg` | [Bertha Wright, niece of the Wright brothers, daughter of Lorin Wright, age five](https://www.loc.gov/item/00653510/) | [1901 Jan.] | No known restrictions. |
| `glass plates/1901-01 00475.jpg` | [Ivonette Wright, age five, niece of the Wright brothers, daughter of Lorin Wright](https://www.loc.gov/item/2001696271/) | [1901 Jan.] | No known restrictions. |
| `glass plates/1901-01-27 00498.jpg` | [Lorin Wright pulling his daughter Leontine, age three, on a sled](https://www.loc.gov/item/2001696293/) | [1901 Jan. 27] | No known restrictions. |
| `glass plates/1901-01-29 00500.jpg` | [Milton Wright, Ivonette Wright, and Leontine Wright seated on sled](https://www.loc.gov/item/2001696295/) | [1901 Jan. 29] | No known restrictions. |
| `glass plates/1902-10-17 00601.jpg` | [Wilbur gliding in level flight, single rear rudder clearly visible; Kitty Hawk, North Carolina](https://www.loc.gov/item/2001696264/) | [1902 Oct. 17] | No known restrictions. |
| `glass plates/1903-12-17 00626.jpg` | [First flight, 120 feet in 12 seconds, 10:35 a.m.; Kitty Hawk, North Carolina](https://www.loc.gov/item/00652085/) | [1903 Dec. 17] | No known restrictions on publication. |
| `glass plates/1904-05 00621.jpg` | [Wilbur and Orville Wright with their second powered machine; Huffman Prairie, Dayton, Ohio](https://www.loc.gov/item/2001696552/) | [1904 May] | No known restrictions. |
| `glass plates/1905 00678.jpg` | [Orville Wright, age 34, head and shoulders, with mustache](https://www.loc.gov/item/2001696608/) | [1905] | No known restrictions. |
| `glass plates/1905 00682.jpg` | [Wilbur Wright, age 38, head and shoulders, about 1905; one of the earliest published photographs of him](https://www.loc.gov/item/2001696612/) | [1905] | No known restrictions. |
| `glass plates/no date 00751.jpg` | [Horace (Buster) Wright, son of Lorin Wright, nephew of Wilbur and Orville](https://www.loc.gov/item/2001696679/) | [between 1890 and 1900] | No known restrictions. |
| `glass plates/1900-1910 00753.jpg` | [Leontine Wright, daughter of Lorin Wright, niece of Wilbur and Orville, three-quarter length](https://www.loc.gov/item/2001696681/) | [between 1900 and 1910] | No known restrictions. |
| `glass plates/1909 01117.jpg` | [WRIGHT FLIGHTS. WRIGHT, MILTON, BISHOP, FATHER OF WILBUR AND ORVILLE WRIGHT, DAYTON, OHIO](https://www.loc.gov/item/2016863808/) | 1909 | No known restrictions on publication. |
| `prints/1909 3c14300.jpg` | [Orville Wright, William Wright, and Katharine Wright, half-length portraits, standing outdoors](https://www.loc.gov/item/95507539/) | 1909 | No known restrictions on publication. |
| `prints/1909 3a38619.jpg` | [Orville and Wilbur Wright, full length portrait, standing, wearing derbies](https://www.loc.gov/item/2016649438/) | 1909 | No known restrictions on publication. |
| `glass plates/1910 00715.jpg` | [Distant view of Bishop Milton Wright during his first ride in an airplane, when Orville attained an altitude of 350 feet at Simms Station, Dayton, Ohio](https://www.loc.gov/item/2001696643/) | [1910] | No known restrictions. |
| `glass plates/1915 00588.jpg` | [Katharine Wright, wearing a leather jacket, cap, and goggles, aboard the Wright Model HS airplane with Orville, 1915](https://www.loc.gov/item/2001696483/) | [1915] | No known restrictions. |
| `glass plates/1915 00754.jpg` | [Group picture of Orville Wright, Bishop Milton Wright, Katharine Wright, Earl N. Findley, nephew Horace Wright, John R. McMahon, and Pliny Williamson, on the porch of Orville's home, Hawthorn Hill; Dayton, Ohio](https://www.loc.gov/item/2001696682/) | [1915] | No known restrictions. |
| `glass plates/1915 00757.jpg` | [Group picture of Orville Wright (standing) and nephew Horace Wright, Earl N. Findley, Piny Williamson, Bishop Milton Wright, John R. McMahon, and Katharine Wright (seated left to right) on the steps of Orville's home, Hawthorn Hill, in Dayton, Ohio](https://www.loc.gov/item/2001696685/) | [1915] | No known restrictions. |
| `glass plates/1914-1928 00742.jpg` | [Front view of Hawthorn Hill in winter; Dayton, Ohio](https://www.loc.gov/item/2001696670/) | [between 1914 and 1928] | No known restrictions. |
| `glass plates/1921-02 00740.jpg` | [Orville with Scipio, a St. Bernard dog he acquired in March, 1917](https://www.loc.gov/item/2001696668/) | [1921 Feb.] | No known restrictions. |
| `prints/1928 3a46870.jpg` | [Orville Wright, bust portrait, facing left](https://www.loc.gov/item/2005687268/) | 1928 | No known restrictions on publication. |

## The film, the telegram and the two texts

| File in `example/` | What it is | Rights |
|---|---|---|
| `1909 Fort Myer.mp4` in `films/` | Thirty silent seconds of [a film of the United States Army](https://catalog.archives.gov/id/24690), 27 July 1909, National Archives 24690, taken from the copy at archive.org/details/H-1185 | a work of the United States government, in the public domain |
| `1903 The telegram.jpg` in `letters/` | [Telegram, Orville Wright to Bishop Milton Wright announcing the first successful powered flight, 17 December [1903]](https://www.loc.gov/item/mcc.061/), Library of Congress, Manuscript Division, Wright Brothers Papers. Only made smaller | the library says that the rights to the unpublished writings of Orville and Wilbur Wright in this collection [have been dedicated to the public](https://www.loc.gov/collections/wilbur-and-orville-wright-papers/about-this-collection/rights-and-access/) |
| `1908 The bat.txt` in `letters/` | A part of "The Wright Brothers' Aeroplane" by Orville and Wilbur Wright, The Century Magazine, September 1908, read in [Project Gutenberg 25420](https://www.gutenberg.org/ebooks/25420) | printed before 1931: in the public domain in the United States |
| `1913 The first flight.txt` in `letters/` | A part of "How We Made the First Flight" by Orville Wright, Flying, December 1913, read in [Project Gutenberg 25420](https://www.gutenberg.org/ebooks/25420) | printed before 1931: in the public domain in the United States |

## On the web page only

`page/pictures/` holds pictures of Mementa itself at work on the sample. `words.webp` shows a part of [a speech by Theodore Roosevelt, recorded in 1912](https://www.loc.gov/item/99391604/), Library of Congress, in the public domain, with the words as the program heard them. The recording is not part of the sample and has nothing to do with the Wright family.
