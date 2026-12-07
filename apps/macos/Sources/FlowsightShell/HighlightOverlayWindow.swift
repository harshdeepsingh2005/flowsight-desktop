import AppKit
import SwiftUI
import FlowsightCore

@MainActor
public final class HighlightOverlayController {
    private var window: NSWindow?

    public init() {}

    public func show(bounds: Bounds, label: String) {
        clear()
        // Global AX/display_points use top-left of primary screen (NSScreen.screens.first) as origin (0,0)
        guard let primaryScreen = NSScreen.screens.first ?? NSScreen.main else { return }

        let primaryHeight = primaryScreen.frame.height
        let pad: Double = 6.0
        let rect = NSRect(
            x: bounds.x - pad,
            y: primaryHeight - (bounds.y + bounds.height) - pad,
            width: bounds.width + pad * 2,
            height: bounds.height + pad * 2
        )

        let overlay = NSWindow(
            contentRect: rect,
            styleMask: .borderless,
            backing: .buffered,
            defer: false
        )
        overlay.isOpaque = false
        overlay.backgroundColor = .clear
        overlay.level = .floating
        overlay.ignoresMouseEvents = true
        overlay.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]

        let view = NSHostingView(rootView: HighlightBoxView(label: label))
        overlay.contentView = view
        overlay.orderFrontRegardless()
        self.window = overlay
    }

    public func clear() {
        window?.orderOut(nil)
        window = nil
    }
}

private struct HighlightBoxView: View {
    let label: String

    var body: some View {
        ZStack(alignment: .topLeading) {
            RoundedRectangle(cornerRadius: 6)
                .stroke(Color.orange, lineWidth: 3)
                .background(RoundedRectangle(cornerRadius: 6).fill(Color.orange.opacity(0.12)))

            Text(label)
                .font(.caption2.bold())
                .padding(.horizontal, 6)
                .padding(.vertical, 2)
                .background(Color.orange)
                .foregroundColor(.black)
                .cornerRadius(4)
                .offset(x: 4, y: -18)
        }
    }
}
