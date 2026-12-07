// naver-vpn 보조 도구 — 비밀값 입력·저장(Keychain), iMessage(문자) OTP 읽기.
// 비밀값은 stdout·argv에 나오지 않는다. 모든 출력은 JSON 한 줄.
//
// usage:
//   helper secret-prompt <account> <message> [--verify-system]   macOS 입력창(가림) → Keychain 저장
//   helper secret-store <account>                                stdin 값 → Keychain 저장(기존 항목 이전용)
//   helper secret-has <account>                                  {"exists":bool}
//   helper otp-check                                             메시지 DB 접근 가능 여부·메시지 수
//   helper otp-senders [--days N]                                최근 6자리 코드 문자를 보낸 번호(코드는 출력 안 함)
//   helper otp-latest --since <unix초> [--sender S] [--wait 초] [--pattern 정규식]   since 이후 첫 코드
//
// Keychain: service "naver-vpn", account "vpn:<별칭>" / "system".
import AppKit
import Foundation
import OpenDirectory
import Security
import SQLite3

let SERVICE = "naver-vpn"

func flag(_ name: String) -> String? {
  guard let i = CommandLine.arguments.firstIndex(of: name), i + 1 < CommandLine.arguments.count else { return nil }
  return CommandLine.arguments[i + 1]
}

func out(_ obj: [String: Any], code: Int32 = 0) -> Never {
  let data = try! JSONSerialization.data(withJSONObject: obj, options: [.sortedKeys])
  print(String(data: data, encoding: .utf8)!)
  exit(code)
}

// MARK: Keychain

func keychainQuery(_ account: String) -> [String: Any] {
  [kSecClass as String: kSecClassGenericPassword,
   kSecAttrService as String: SERVICE,
   kSecAttrAccount as String: account]
}

func secretExists(_ account: String) -> Bool {
  SecItemCopyMatching(keychainQuery(account) as CFDictionary, nil) == errSecSuccess
}

// security CLI가 항목을 만들어야 이후 `security find-generic-password -w`가 승인 창 없이 읽는다.
// 값은 argv가 아니라 stdin으로 전달(-w를 값 없이 주면 stdin에서 두 번 읽음)
func storeSecret(_ account: String, _ value: String) -> OSStatus {
  guard !value.contains("\n") else { return errSecParam }
  let p = Process()
  p.executableURL = URL(fileURLWithPath: "/usr/bin/security")
  p.arguments = ["add-generic-password", "-U", "-s", SERVICE, "-a", account, "-l", "naver-vpn \(account)", "-w"]
  let pipe = Pipe()
  p.standardInput = pipe
  p.standardOutput = FileHandle.nullDevice
  p.standardError = FileHandle.nullDevice
  do { try p.run() } catch { return errSecIO }
  pipe.fileHandleForWriting.write("\(value)\n\(value)\n".data(using: .utf8)!)
  try? pipe.fileHandleForWriting.close()
  p.waitUntilExit()
  return p.terminationStatus == 0 && secretExists(account) ? errSecSuccess : errSecIO
}

func verifySystemPassword(_ password: String) -> Bool {
  guard let node = try? ODNode(session: ODSession.default(), type: ODNodeType(kODNodeTypeLocalNodes)),
        let record = try? node.record(withRecordType: kODRecordTypeUsers, name: NSUserName(), attributes: nil)
  else { return false }
  return (try? record.verifyPassword(password)) != nil
}

func promptSecret(message: String, error: String?) -> String? {
  let app = NSApplication.shared
  app.setActivationPolicy(.accessory)
  app.activate(ignoringOtherApps: true)
  let alert = NSAlert()
  alert.messageText = "naver-vpn 설정"
  alert.informativeText = (error.map { "⚠️ \($0)\n\n" } ?? "") + message
    + "\n\n입력값은 이 Mac의 Keychain에만 저장되고 에이전트에게 보이지 않습니다."
  alert.addButton(withTitle: "저장")
  alert.addButton(withTitle: "취소")
  let field = NSSecureTextField(frame: NSRect(x: 0, y: 0, width: 280, height: 24))
  alert.accessoryView = field
  alert.window.initialFirstResponder = field
  alert.window.level = .floating
  guard alert.runModal() == .alertFirstButtonReturn else { return nil }
  return field.stringValue
}

// MARK: Messages DB

// NAVER_VPN_CHAT_DB — 테스트용 DB 경로
let chatDB = ProcessInfo.processInfo.environment["NAVER_VPN_CHAT_DB"] ?? NSHomeDirectory() + "/Library/Messages/chat.db"

func openDB() -> OpaquePointer? {
  var db: OpaquePointer?
  guard sqlite3_open_v2("file:\(chatDB)?mode=ro", &db, SQLITE_OPEN_READONLY | SQLITE_OPEN_URI, nil) == SQLITE_OK else { return nil }
  // 권한 없으면 open은 성공하고 첫 쿼리에서 실패한다
  guard sqlite3_exec(db, "select 1 from message limit 1", nil, nil, nil) == SQLITE_OK else { sqlite3_close(db); return nil }
  return db
}

// 최근 macOS는 본문을 text 대신 attributedBody(typedstream NSAttributedString)에만 둔다
func messageText(_ stmt: OpaquePointer?, textCol: Int32, bodyCol: Int32) -> String? {
  if let c = sqlite3_column_text(stmt, textCol) { return String(cString: c) }
  guard let blob = sqlite3_column_blob(stmt, bodyCol) else { return nil }
  let data = Data(bytes: blob, count: Int(sqlite3_column_bytes(stmt, bodyCol)))
  return (NSUnarchiver.unarchiveObject(with: data) as? NSAttributedString)?.string
}

// message.date — 2001-01-01 기준, 최근 버전은 ns
func appleToUnix(_ v: Int64) -> Double {
  let s = v > 1_000_000_000_000 ? Double(v) / 1e9 : Double(v)
  return s + 978_307_200
}
func unixToApple(_ u: Double) -> Int64 { Int64((u - 978_307_200) * 1e9) }

// --pattern으로 바꿀 수 있음. 첫 캡처 그룹이 코드
let codeRegex = try! NSRegularExpression(pattern: flag("--pattern") ?? "(?<!\\d)(\\d{6})(?!\\d)")
func extractCode(_ text: String) -> String? {
  let range = NSRange(text.startIndex..., in: text)
  guard let m = codeRegex.firstMatch(in: text, range: range), let r = Range(m.range(at: 1), in: text) else { return nil }
  return String(text[r])
}

struct Msg { let sender: String; let at: Double; let text: String }

func incoming(since: Double, sender: String?) -> [Msg] {
  guard let db = openDB() else { return [] }
  defer { sqlite3_close(db) }
  var sql = """
    select coalesce(h.id, ''), m.date, m.text, m.attributedBody from message m
    left join handle h on h.ROWID = m.handle_id
    where m.is_from_me = 0 and m.date >= ?
    """
  if sender != nil { sql += " and h.id = ?" }
  sql += " order by m.date asc"
  var stmt: OpaquePointer?
  guard sqlite3_prepare_v2(db, sql, -1, &stmt, nil) == SQLITE_OK else { return [] }
  defer { sqlite3_finalize(stmt) }
  sqlite3_bind_int64(stmt, 1, unixToApple(since))
  if let sender { sqlite3_bind_text(stmt, 2, sender, -1, unsafeBitCast(-1, to: sqlite3_destructor_type.self)) }
  var rows: [Msg] = []
  while sqlite3_step(stmt) == SQLITE_ROW {
    guard let text = messageText(stmt, textCol: 2, bodyCol: 3) else { continue }
    rows.append(Msg(sender: String(cString: sqlite3_column_text(stmt, 0)), at: appleToUnix(sqlite3_column_int64(stmt, 1)), text: text))
  }
  return rows
}

// MARK: main

let args = CommandLine.arguments
guard args.count >= 2 else { out(["ok": false, "error": "usage: helper <command> ..."], code: 64) }

switch args[1] {
case "secret-prompt":
  guard args.count >= 4 else { out(["ok": false, "error": "usage: secret-prompt <account> <message> [--verify-system]"], code: 64) }
  let verify = args.contains("--verify-system")
  var error: String? = nil
  for _ in 0..<3 {
    guard let value = promptSecret(message: args[3], error: error) else { out(["ok": false, "error": "cancelled"], code: 1) }
    if value.isEmpty { error = "값이 비어 있습니다."; continue }
    if verify && !verifySystemPassword(value) { error = "Mac 로그인 암호가 맞지 않습니다."; continue }
    let status = storeSecret(args[2], value)
    out(["ok": status == errSecSuccess, "account": args[2], "verified": verify, "status": Int(status)], code: status == errSecSuccess ? 0 : 1)
  }
  out(["ok": false, "error": error ?? "failed"], code: 1)

case "secret-store":
  guard args.count >= 3 else { out(["ok": false, "error": "usage: secret-store <account>"], code: 64) }
  var value = String(data: FileHandle.standardInput.readDataToEndOfFile(), encoding: .utf8) ?? ""
  if value.hasSuffix("\n") { value.removeLast() }
  guard !value.isEmpty else { out(["ok": false, "error": "empty stdin"], code: 1) }
  let status = storeSecret(args[2], value)
  out(["ok": status == errSecSuccess, "account": args[2], "status": Int(status)], code: status == errSecSuccess ? 0 : 1)

case "secret-has":
  guard args.count >= 3 else { out(["ok": false, "error": "usage: secret-has <account>"], code: 64) }
  out(["ok": true, "account": args[2], "exists": secretExists(args[2])])

case "otp-check":
  guard let db = openDB() else {
    out(["ok": false, "readable": false, "error": "메시지 DB를 읽을 수 없음 — 이 터미널 앱에 전체 디스크 접근 권한 필요"])
  }
  var stmt: OpaquePointer?
  sqlite3_prepare_v2(db, "select count(*), coalesce(max(date), 0) from message", -1, &stmt, nil)
  sqlite3_step(stmt)
  let count = sqlite3_column_int64(stmt, 0), last = sqlite3_column_int64(stmt, 1)
  sqlite3_finalize(stmt); sqlite3_close(db)
  out(["ok": true, "readable": true, "messageCount": count, "lastMessageAt": count > 0 ? appleToUnix(last) : NSNull()])

case "otp-senders":
  let days = Double(flag("--days") ?? "30") ?? 30
  var stats: [String: (n: Int, last: Double, vpn: Bool)] = [:]
  for m in incoming(since: Date().timeIntervalSince1970 - days * 86400, sender: nil) where extractCode(m.text) != nil {
    let prev = stats[m.sender] ?? (0, 0, false)
    stats[m.sender] = (prev.n + 1, m.at, prev.vpn || m.text.range(of: "VPN", options: .caseInsensitive) != nil)
  }
  let list = stats.map { k, v -> [String: Any] in ["sender": k, "mentionsVPN": v.vpn, "count": v.n, "lastAt": v.last] }
    .sorted { ($0["lastAt"] as! Double) > ($1["lastAt"] as! Double) }
  out(["ok": true, "senders": list])

case "otp-latest":
  guard let since = Double(flag("--since") ?? "") else { out(["ok": false, "error": "--since <unix초> 필요"], code: 64) }
  let sender = flag("--sender")
  let deadline = Date().addingTimeInterval(Double(flag("--wait") ?? "0") ?? 0)
  repeat {
    for m in incoming(since: since, sender: sender) {
      if let code = extractCode(m.text) { out(["ok": true, "otp": code, "sender": m.sender, "at": m.at]) }
    }
    if Date() < deadline { Thread.sleep(forTimeInterval: 2) }
  } while Date() < deadline
  out(["ok": false, "error": "no otp since \(since)"], code: 1)

default:
  out(["ok": false, "error": "unknown command \(args[1])"], code: 64)
}
