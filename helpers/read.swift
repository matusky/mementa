// Reads the text in pictures with Apple's own reader, on this Mac. In: one path on each line. Out: one line of JSON for each picture.
import Foundation
import Vision
import ImageIO

while let path = readLine() {
  autoreleasepool {
    var lines: [[Any]] = []
    let url = URL(fileURLWithPath: path) as CFURL
    if let src = CGImageSourceCreateWithURL(url, nil), let img = CGImageSourceCreateImageAtIndex(src, 0, nil) {
      let about = CGImageSourceCopyPropertiesAtIndex(src, 0, nil) as? [CFString: Any]
      let up = CGImagePropertyOrientation(rawValue: (about?[kCGImagePropertyOrientation] as? UInt32) ?? 1) ?? .up
      let r = VNRecognizeTextRequest()
      r.recognitionLevel = .accurate
      r.usesLanguageCorrection = !CommandLine.arguments.contains("--dates")
      if #available(macOS 13.0, *) { r.automaticallyDetectsLanguage = true }
      try? VNImageRequestHandler(cgImage: img, orientation: up, options: [:]).perform([r])
      for o in r.results ?? [] {
        if let t = o.topCandidates(1).first { lines.append([t.string, (Double(t.confidence) * 100).rounded() / 100]) }
      }
    }
    if let d = try? JSONSerialization.data(withJSONObject: ["path": path, "lines": lines]) { print(String(data: d, encoding: .utf8)!); fflush(stdout) }
  }
}
