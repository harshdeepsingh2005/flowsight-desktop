import CoreGraphics
import Foundation
import Vision
import FlowsightCore

public enum VisionOCRService {
    public static func recognizeText(in image: CGImage, frameId: String, timestamp: String) -> [OCRBox] {
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        request.usesLanguageCorrection = true

        let handler = VNImageRequestHandler(cgImage: image, options: [:])
        do {
            try handler.perform([request])
        } catch {
            return []
        }

        guard let observations = request.results else { return [] }
        let imgW = Double(image.width)
        let imgH = Double(image.height)

        var boxes: [OCRBox] = []
        boxes.reserveCapacity(observations.count)
        for obs in observations {
            guard let top = obs.topCandidates(1).first else { continue }
            let norm = obs.boundingBox
            let w = max(1.0, norm.width * imgW)
            let h = max(1.0, norm.height * imgH)
            let x = norm.origin.x * imgW
            // Vision origin is bottom-left; convert to top-left screenshot_pixels
            let y = (1.0 - norm.origin.y - norm.height) * imgH
            let bounds = Bounds(x: x, y: y, width: w, height: h, coordinateSpace: .screenshotPixels)
            boxes.append(
                OCRBox(
                    text: top.string,
                    bounds: bounds,
                    confidence: Double(top.confidence),
                    frameId: frameId,
                    timestamp: timestamp
                )
            )
        }
        return boxes
    }
}
