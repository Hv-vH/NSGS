import AppKit
import Foundation

let destination = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
try FileManager.default.createDirectory(at: destination, withIntermediateDirectories: true)
for logicalSize in [16, 32, 128, 256, 512] {
    for scale in [1, 2] {
        let pixels = logicalSize * scale
        let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: pixels, pixelsHigh: pixels,
                                      bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true,
                                      isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
        bitmap.size = NSSize(width: pixels, height: pixels)
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)
        let transform = AffineTransform(scale: CGFloat(pixels) / 1024)
        (transform as NSAffineTransform).concat()
        let rect = NSRect(x: 64, y: 64, width: 896, height: 896)
        let tile = NSBezierPath(roundedRect: rect, xRadius: 210, yRadius: 210)
        NSColor(calibratedRed: 0.10, green: 0.14, blue: 0.19, alpha: 1).setFill(); tile.fill()
        let border = NSBezierPath(roundedRect: NSRect(x: 206, y: 174, width: 612, height: 676), xRadius: 72, yRadius: 72)
        border.lineWidth = 22
        NSColor(calibratedRed: 0.92, green: 0.68, blue: 0.32, alpha: 1).setStroke(); border.stroke()
        let text = "杀" as NSString
        let attributes: [NSAttributedString.Key: Any] = [.font: NSFont.systemFont(ofSize: 420, weight: .semibold),
                                                        .foregroundColor: NSColor(calibratedRed: 0.97, green: 0.87, blue: 0.68, alpha: 1)]
        let size = text.size(withAttributes: attributes)
        text.draw(at: NSPoint(x: (1024 - size.width) / 2, y: (1024 - size.height) / 2 + 5), withAttributes: attributes)
        NSGraphicsContext.restoreGraphicsState()
        let name = "icon_\(logicalSize)x\(logicalSize)" + (scale == 2 ? "@2x" : "") + ".png"
        try bitmap.representation(using: .png, properties: [:])!.write(to: destination.appendingPathComponent(name))
    }
}
