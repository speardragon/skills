// 에이전트가 화면을 조작하는 동안 모든 모니터 가장자리에 glow를, 조작 중인 영역에 커서·강조 테두리를 그린다.
// - 표시 전용: 클릭 통과(ignoresMouseEvents), 포커스·활성화 없음, 실제 마우스 포인터는 움직이지 않음
// - 화면 캡처에서 제외(sharingType = .none) — 스킬의 상태 확인 스크린샷을 가리지 않게
// - 제어는 상태 디렉터리의 파일로만 받는다(overlay.sh가 씀):
//     focus: "x y w h label" (좌상단 원점 전역 좌표, pt) / 빈 파일이면 커서 숨김
//     mode:  "idle" 또는 "input" (input = 키보드 입력 중, 경고색)
// - owner 프로세스가 사라지거나 ttl이 지나면 스스로 종료 — trap이 못 돈 경우에도 glow가 남지 않게
// usage: overlay <stateDir> <ownerPid> <ttlSec>
import AppKit

let args = CommandLine.arguments
guard args.count >= 4, let ownerPid = Int32(args[2]), let ttl = Double(args[3]) else {
  FileHandle.standardError.write("usage: overlay <stateDir> <ownerPid> <ttlSec>\n".data(using: .utf8)!)
  exit(64)
}
let stateDir = URL(fileURLWithPath: args[1])
let startedAt = Date()

final class Shared {
  var mode = "idle"
  var label = ""
  // 전역 좌표(AppKit, 좌하단 원점)
  var target: NSRect? = nil
  var cursor = NSPoint.zero
  var cursorFrom = NSPoint.zero
  var moveStart = Date.distantPast
  var phase: CGFloat = 0
}
let shared = Shared()

// CDP·agent-desktop 좌표는 주 화면 좌상단 원점 → AppKit 좌하단 원점으로 변환
func toAppKit(_ r: NSRect) -> NSRect {
  let primaryHeight = NSScreen.screens.first?.frame.height ?? 0
  return NSRect(x: r.minX, y: primaryHeight - r.minY - r.height, width: r.width, height: r.height)
}

@MainActor func accent() -> NSColor {
  shared.mode == "input"
    ? NSColor(calibratedRed: 1.0, green: 0.42, blue: 0.25, alpha: 1)
    : NSColor(calibratedRed: 0.49, green: 0.36, blue: 1.0, alpha: 1)
}

final class OverlayView: NSView {
  override var isFlipped: Bool { false }

  override func draw(_ dirtyRect: NSRect) {
    guard let window = window else { return }
    let color = accent()
    let pulse = 0.55 + 0.45 * (0.5 + 0.5 * sin(shared.phase))

    // 가장자리 glow — 안쪽으로 갈수록 옅어지는 테두리 여러 겹
    let layers = 14
    for i in 0..<layers {
      let t = CGFloat(i) / CGFloat(layers)
      let inset = CGFloat(i) * 2.2
      let path = NSBezierPath(rect: bounds.insetBy(dx: inset, dy: inset))
      path.lineWidth = 2.4
      color.withAlphaComponent((1 - t) * (1 - t) * 0.55 * pulse).setStroke()
      path.stroke()
    }

    // 상단 안내 문구
    let text = shared.mode == "input"
      ? "⌨︎ 에이전트가 키보드 입력 중 — 마우스·키보드를 건드리지 마세요"
      : "에이전트가 VPN 앱을 조작 중 — 화면을 건드리지 마세요"
    let attrs: [NSAttributedString.Key: Any] = [
      .font: NSFont.systemFont(ofSize: 13, weight: .semibold),
      .foregroundColor: NSColor.white,
    ]
    let size = (text as NSString).size(withAttributes: attrs)
    let pill = NSRect(x: bounds.midX - size.width / 2 - 14, y: bounds.maxY - size.height - 40,
                      width: size.width + 28, height: size.height + 12)
    color.withAlphaComponent(0.88).setFill()
    NSBezierPath(roundedRect: pill, xRadius: pill.height / 2, yRadius: pill.height / 2).fill()
    (text as NSString).draw(at: NSPoint(x: pill.minX + 14, y: pill.minY + 6), withAttributes: attrs)

    // 조작 중인 영역 강조 + 커서
    guard let target = shared.target else { return }
    let origin = window.frame.origin
    let local = target.offsetBy(dx: -origin.x, dy: -origin.y)
    if local.intersects(bounds) {
      let box = NSBezierPath(roundedRect: local.insetBy(dx: -4, dy: -4), xRadius: 6, yRadius: 6)
      color.withAlphaComponent(0.18).setFill(); box.fill()
      box.lineWidth = 2.5
      color.withAlphaComponent(0.95).setStroke(); box.stroke()
    }

    let p = NSPoint(x: shared.cursor.x - origin.x, y: shared.cursor.y - origin.y)
    guard bounds.insetBy(dx: -40, dy: -40).contains(p) else { return }
    let arrow = NSBezierPath()
    let s: CGFloat = 1.4
    let pts: [(CGFloat, CGFloat)] = [(0, 0), (0, -17), (4.5, -12.5), (7.5, -19.5), (10.5, -18), (7.5, -11.5), (13, -11.5)]
    arrow.move(to: NSPoint(x: p.x + pts[0].0 * s, y: p.y + pts[0].1 * s))
    for (x, y) in pts.dropFirst() { arrow.line(to: NSPoint(x: p.x + x * s, y: p.y + y * s)) }
    arrow.close()
    NSGraphicsContext.saveGraphicsState()
    let shadow = NSShadow(); shadow.shadowBlurRadius = 6; shadow.shadowColor = color.withAlphaComponent(0.9)
    shadow.set()
    NSColor.white.setFill(); arrow.fill()
    NSGraphicsContext.restoreGraphicsState()
    arrow.lineWidth = 1.5
    NSColor(calibratedWhite: 0.07, alpha: 1).setStroke(); arrow.stroke()

    if !shared.label.isEmpty {
      let la: [NSAttributedString.Key: Any] = [.font: NSFont.systemFont(ofSize: 11, weight: .medium), .foregroundColor: NSColor.white]
      let ls = (shared.label as NSString).size(withAttributes: la)
      let lr = NSRect(x: p.x + 20, y: p.y - 34, width: ls.width + 14, height: ls.height + 6)
      color.withAlphaComponent(0.92).setFill()
      NSBezierPath(roundedRect: lr, xRadius: 5, yRadius: 5).fill()
      (shared.label as NSString).draw(at: NSPoint(x: lr.minX + 7, y: lr.minY + 3), withAttributes: la)
    }
  }
}

@MainActor var windows: [NSWindow] = []

@MainActor func buildWindows() {
  windows.forEach { $0.orderOut(nil) }
  windows = NSScreen.screens.map { screen in
    let w = NSWindow(contentRect: screen.frame, styleMask: .borderless, backing: .buffered, defer: false)
    w.setFrame(screen.frame, display: false)
    w.isOpaque = false
    w.backgroundColor = .clear
    w.hasShadow = false
    w.ignoresMouseEvents = true
    w.level = .screenSaver
    w.collectionBehavior = [.canJoinAllSpaces, .stationary, .fullScreenAuxiliary, .ignoresCycle]
    w.sharingType = .none
    w.contentView = OverlayView(frame: NSRect(origin: .zero, size: screen.frame.size))
    w.orderFrontRegardless()
    return w
  }
}

func readState(_ name: String) -> String? {
  try? String(contentsOf: stateDir.appendingPathComponent(name), encoding: .utf8)
}

var lastFocus = ""
@MainActor func poll() {
  if kill(ownerPid, 0) != 0 || Date().timeIntervalSince(startedAt) > ttl { NSApp.terminate(nil) }
  if !FileManager.default.fileExists(atPath: stateDir.path) { NSApp.terminate(nil) }

  shared.mode = (readState("mode") ?? "idle").trimmingCharacters(in: .whitespacesAndNewlines)
  let focus = (readState("focus") ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
  guard focus != lastFocus else { return }
  lastFocus = focus
  let parts = focus.split(separator: " ", maxSplits: 4, omittingEmptySubsequences: true)
  guard parts.count >= 4, let x = Double(parts[0]), let y = Double(parts[1]),
        let w = Double(parts[2]), let h = Double(parts[3]) else {
    shared.target = nil; shared.label = ""; return
  }
  let rect = toAppKit(NSRect(x: x, y: y, width: w, height: h))
  shared.target = rect
  shared.label = parts.count == 5 ? String(parts[4]) : ""
  shared.cursorFrom = shared.cursor == .zero ? NSPoint(x: rect.midX - 120, y: rect.midY - 80) : shared.cursor
  shared.moveStart = Date()
}

@MainActor func tick() {
  shared.phase += 0.12
  if shared.target != nil {
    let dest = NSPoint(x: shared.target!.midX, y: shared.target!.midY)
    let t = min(1, Date().timeIntervalSince(shared.moveStart) / 0.35)
    let e = CGFloat(1 - pow(1 - t, 3))
    shared.cursor = NSPoint(x: shared.cursorFrom.x + (dest.x - shared.cursorFrom.x) * e,
                            y: shared.cursorFrom.y + (dest.y - shared.cursorFrom.y) * e)
  }
  windows.forEach { $0.contentView?.needsDisplay = true }
}

// 타이머·알림은 모두 main 큐에서 돈다
MainActor.assumeIsolated {
  let app = NSApplication.shared
  app.setActivationPolicy(.accessory)
  buildWindows()
  NotificationCenter.default.addObserver(forName: NSApplication.didChangeScreenParametersNotification,
                                         object: nil, queue: .main) { _ in MainActor.assumeIsolated { buildWindows() } }
  Timer.scheduledTimer(withTimeInterval: 0.1, repeats: true) { _ in MainActor.assumeIsolated { poll() } }
  Timer.scheduledTimer(withTimeInterval: 1.0 / 30, repeats: true) { _ in MainActor.assumeIsolated { tick() } }
  signal(SIGTERM) { _ in exit(0) }
  app.run()
}
