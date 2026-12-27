# Repairing a picture

A repair is always a second picture. The original stays as it is; the copy stands beside it, says what was done to it, and can be thrown away. Repair only what somebody asked for.

On the page of a picture press **Make a repaired copy**, look at both with the slider, then keep it or not. Or: `python3 mementa.py repair <id> --do edges,dust --by "Rosa"`.

| Step | What it does | Tool |
|---|---|---|
| `turn=90` | turns it | `repair` |
| `straight=-1.5` | sets it straight by a few degrees | `repair` |
| `edges` | cuts off the scanner's border and sets the print straight | `repair` |
| `color` | brings back faded color and light | `repair` |
| `dust` | takes out specks and thin scratches in calm places. It leaves faces, twigs, grass and lace alone | `repair` |
| `sharp` | a little sharper | `repair` |
| `scratches` | fills larger scratches and stains that you paint over | `scratches` |
| `portraits` | draws faces again | `portraits` |
| `paint` | adds color to a black and white picture | `color` |

The first six are plain arithmetic. The last three are models, and **what they add is invented**:

- `scratches` ([LaMa](https://github.com/advimman/lama), Apache 2.0) is good with a crease or a spot. With a large missing corner it makes a gray blur.
- `portraits` ([GFPGAN](https://github.com/TencentARC/GFPGAN)) draws a likely face. It may not look like the person, and the page says so. Its license is Apache 2.0, but it holds parts of [others](https://github.com/TencentARC/GFPGAN/blob/master/LICENSE) that are for non-commercial use only. It learned from FFHQ, faces from Flickr.
- `paint` ([DDColor](https://github.com/piddnad/DDColor), Apache 2.0) guesses every color. The dress may have been green.

A repaired copy goes to nobody outside unless everybody in the original has said yes.
