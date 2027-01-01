// Looks for cats and dogs, and for objects such as a car or a boat, with Apple's own Vision, on this Mac. It asks nobody and loads nothing.
// In: one line for each file: id TAB photo|film TAB path. First argument: a folder for the stills of films. Out: one line of JSON for each file.
// With - in place of the folder no still is kept. Of a film also "seen": every object that was there at least once, surely.
//   {"id", "animals": [{"what", "p", "box": [left, top, width, height], "v": how it looks, as numbers, "t", "still", "r"}], "words": {"car": 0.8}}
import AVFoundation
import Foundation
import ImageIO
import Vision

let stills = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "-"
setvbuf(stdout, nil, _IOLBF, 0)
let line = DispatchQueue(label: "line")
func tell(_ o: [String: Any]) {
  if let d = try? JSONSerialization.data(withJSONObject: o) { line.sync { print(String(data: d, encoding: .utf8)!) } }
}

/// how the animal alone looks: 32-bit numbers, the lowest byte first, as base64
func looks(_ img: CGImage, _ b: CGRect) -> String? {
  let r = CGRect(x: b.minX * Double(img.width), y: (1 - b.maxY) * Double(img.height), width: b.width * Double(img.width), height: b.height * Double(img.height)).integral.intersection(CGRect(x: 0, y: 0, width: img.width, height: img.height))
  guard r.width >= 24, r.height >= 24, let c = img.cropping(to: r) else { return nil }
  let q = VNGenerateImageFeaturePrintRequest()
  try? VNImageRequestHandler(cgImage: c, options: [:]).perform([q])
  guard let o = q.results?.first as? VNFeaturePrintObservation, o.elementType == .float else { return nil }
  return o.data.base64EncodedString()
}

func see(_ img: CGImage) throws -> ([[String: Any]], [String: Double]) {
  let a = VNRecognizeAnimalsRequest(), c = VNClassifyImageRequest()
  try VNImageRequestHandler(cgImage: img, options: [:]).perform([a, c])
  let animals: [[String: Any]] = (a.results ?? []).compactMap { r in
    guard let l = r.labels.max(by: { $0.confidence < $1.confidence }) else { return nil }
    let b = r.boundingBox.intersection(CGRect(x: 0, y: 0, width: 1, height: 1))
    if b.isNull || b.width <= 0 || b.height <= 0 { return nil }
    var o: [String: Any] = ["what": l.identifier.lowercased(), "p": Double(l.confidence), "box": [b.minX, 1 - b.maxY, b.width, b.height]]
    if let v = looks(img, b) { o["v"] = v }
    return o
  }
  var words: [String: Double] = [:]
  for w in c.results ?? [] where w.confidence > 0.25 { words[w.identifier] = (Double(w.confidence) * 100).rounded() / 100 }
  return (animals, words)
}

func photo(_ id: String, _ path: String) {
  let how = [kCGImageSourceCreateThumbnailFromImageAlways: true, kCGImageSourceCreateThumbnailWithTransform: true, kCGImageSourceThumbnailMaxPixelSize: 2000] as CFDictionary      // the way up a person sees it
  guard let s = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil), let img = CGImageSourceCreateThumbnailAtIndex(s, 0, how), let (a, w) = try? see(img) else { return tell(["id": id, "error": "cannot be read"]) }
  tell(["id": id, "animals": a, "words": w])
}

/// one look every six seconds, and never more than 300 looks for one film. A moment with an animal is kept as a still
func film(_ id: String, _ path: String) {
  let f = AVURLAsset(url: URL(fileURLWithPath: path)), g = AVAssetImageGenerator(asset: f), long = CMTimeGetSeconds(f.duration)
  guard long.isFinite, long > 0 else { return tell(["id": id, "error": "cannot be read"]) }
  let step = max(6, long / 300)
  g.appliesPreferredTrackTransform = true
  g.maximumSize = CGSize(width: 1000, height: 1000)
  g.requestedTimeToleranceBefore = CMTime(seconds: 1, preferredTimescale: 600)
  g.requestedTimeToleranceAfter = g.requestedTimeToleranceBefore
  var animals: [[String: Any]] = [], count: [String: Int] = [:], looked = 0, t = min(step, long) / 2
  while t < long {
    autoreleasepool {
      var at = CMTime.zero
      if let img = try? g.copyCGImage(at: CMTime(seconds: t, preferredTimescale: 600), actualTime: &at), let (a, w) = try? see(img) {
        looked += 1
        for (k, p) in w where p > 0.5 { count[k, default: 0] += 1 }
        let sec = (CMTimeGetSeconds(at) * 10).rounded() / 10, name = "\(id)-\(Int(sec * 10)).jpg"
        if !a.isEmpty, stills != "-", let d = CGImageDestinationCreateWithURL(URL(fileURLWithPath: stills + "/" + name) as CFURL, "public.jpeg" as CFString, 1, nil) {
          CGImageDestinationAddImage(d, img, [kCGImageDestinationLossyCompressionQuality: 0.82] as CFDictionary)
          if CGImageDestinationFinalize(d) { animals += a.map { $0.merging(["t": sec, "still": name, "r": Double(img.width) / Double(img.height)]) { x, _ in x } } }
        }
      }
    }
    t += step
  }
  if looked == 0 { return tell(["id": id, "error": "cannot be read"]) }
  tell(["id": id, "animals": animals, "seen": Array(count.keys), "words": Dictionary(uniqueKeysWithValues: count.filter { $0.value > 1 || looked < 4 }.map { ($0.key, 1.0) })])
}

var jobs: [[String]] = []
while let l = readLine() { let p = l.components(separatedBy: "\t"); if p.count == 3 { jobs.append(p) } }
let few = DispatchSemaphore(value: 2), all = DispatchGroup()      // two at a time: the computer stays usable
for j in jobs {
  few.wait()
  all.enter()
  DispatchQueue.global(qos: .utility).async {
    autoreleasepool { j[1] == "film" ? film(j[0], j[2]) : photo(j[0], j[2]) }
    few.signal()
    all.leave()
  }
}
all.wait()
