import SwiftUI
import AppKit
import NSGSCore

/// The everyday window deliberately exposes just the two session actions.
struct PlayView: View {
    @Bindable var store: LauncherStore
    @Environment(\.colorScheme) private var scheme
    private var palette: LauncherPalette { LauncherPalette(dark: scheme == .dark) }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Spacer(minLength: 28)
            HStack(spacing: 10) {
                Image(nsImage: NSApp.applicationIconImage)
                    .resizable().frame(width: 30, height: 30).accessibilityHidden(true)
                Text("NSGS").font(.system(size: 12, weight: .semibold)).tracking(3)
            }
            Rectangle().fill(palette.gold).frame(width: 32, height: 2)
                .padding(.top, 20).padding(.bottom, 16).accessibilityHidden(true)
            Text("三国杀").font(.custom("Songti SC", size: 48).weight(.bold)).tracking(4)
                .accessibilityAddTraits(.isHeader)
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Circle().fill(palette.gold).frame(width: 6, height: 6)
                    .alignmentGuide(.firstTextBaseline) { $0[VerticalAlignment.center] + 3 }
                    .accessibilityHidden(true)
                Text(store.homeStatus).font(.system(size: 13)).foregroundStyle(palette.muted)
                    .lineLimit(3).fixedSize(horizontal: false, vertical: true)
            }
            .frame(minHeight: 22, alignment: .leading).padding(.top, 14)
            .accessibilityElement(children: .combine).help(store.problem ?? store.explanation)
            Spacer(minLength: 24)
            HStack(spacing: 12) {
                Button("开始三国杀") { Task { await store.startGame() } }
                    .buttonStyle(LauncherButtonStyle(primary: true, palette: palette))
                    .disabled(!store.canPressStart).accessibilityIdentifier("start-game")
                Button("结束三国杀") { store.confirmExit = true }
                    .buttonStyle(LauncherButtonStyle(primary: false, palette: palette))
                    .disabled(!store.canExit).accessibilityIdentifier("end-session")
            }
        }
        .padding(.horizontal, 32).padding(.top, 20).padding(.bottom, 32)
        .foregroundStyle(palette.ink)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(palette.paper.ignoresSafeArea())
    }
}

struct LauncherPalette {
    let dark: Bool
    var paper: Color { dark ? Color(red: 36/255, green: 39/255, blue: 37/255) : Color(red: 243/255, green: 239/255, blue: 230/255) }
    var ink: Color { dark ? Color(red: 243/255, green: 239/255, blue: 230/255) : Color(red: 36/255, green: 39/255, blue: 37/255) }
    var muted: Color { dark ? Color(red: 183/255, green: 178/255, blue: 167/255) : Color(red: 109/255, green: 106/255, blue: 98/255) }
    var gold: Color { dark ? Color(red: 200/255, green: 170/255, blue: 116/255) : Color(red: 146/255, green: 116/255, blue: 66/255) }
}

struct LauncherButtonStyle: ButtonStyle {
    let primary: Bool
    let palette: LauncherPalette
    @Environment(\.isEnabled) private var enabled
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var hovered = false

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.system(size: 14, weight: .medium)).tracking(1)
            .frame(maxWidth: .infinity).frame(height: 52)
            .foregroundStyle(primary ? palette.paper : palette.ink)
            .background(primary ? palette.ink : palette.ink.opacity(hovered && enabled ? 0.06 : 0), in: RoundedRectangle(cornerRadius: 12))
            .overlay(RoundedRectangle(cornerRadius: 12).strokeBorder(palette.ink.opacity(primary ? 0 : 0.16), lineWidth: 1))
            .opacity(enabled ? (configuration.isPressed ? 0.78 : hovered ? 0.9 : 1) : 0.32)
            .contentShape(RoundedRectangle(cornerRadius: 12))
            .onHover { hovered = $0 }
            .animation(reduceMotion ? nil : .easeOut(duration: 0.14), value: configuration.isPressed)
            .animation(reduceMotion ? nil : .easeOut(duration: 0.14), value: hovered)
    }
}
