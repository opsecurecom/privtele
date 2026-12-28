import Foundation
import UIKit
import SwiftUI

// Deliberately isolated from TelegramCore and its account/session/network APIs.
private struct StudioGift: Codable, Equatable, Identifiable {
    var id = UUID()
    var title: String
    var serial: String
    var artwork: String
}

private struct StudioDraft: Codable, Equatable {
    var name = "Studio profile"
    var username = "preview"
    var phone = ""
    var emoji = "✦"
    var premium = false
    var badge = "None"
    var stars = "0"
    var ton = "0"
    var rating = "0"
    var theme = "Midnight"
    var gifts: [StudioGift] = []
    var showOnProfile: Bool? = true
    var copiedColors: [UInt32]? = nil
    var referenceCount: Int? = nil
}

private struct StudioStore {
    let key: String
    init(accountKey: String) { self.key = "studiogram.local.preview.v1." + accountKey }
    func saved() -> StudioDraft? {
        guard let data = UserDefaults.standard.data(forKey: key) else { return nil }
        return try? JSONDecoder().decode(StudioDraft.self, from: data)
    }
    func load() -> StudioDraft { saved() ?? StudioDraft() }
    func save(_ value: StudioDraft) {
        if let data = try? JSONEncoder().encode(value) { UserDefaults.standard.set(data, forKey: key) }
    }
    func reset() { UserDefaults.standard.removeObject(forKey: key) }
}

// Only display data, never a Telegram peer, payment, gift ownership or authentication object.
public struct StudioProfileAppearance {
    public let name: String
    public let status: String
    public let details: String
    public let collectibleNames: [String]
    public let colors: [UInt32]
}

private func studioColors(_ draft: StudioDraft) -> [UInt32] {
    if draft.theme == "Copied colors", let colors = draft.copiedColors, colors.count == 2 { return colors }
    switch draft.theme {
    case "Amethyst": return [0x502C82, 0x25163B]
    case "Forest": return [0x226B55, 0x0B302B]
    case "Rose": return [0x934567, 0x45102E]
    default: return [0x344D86, 0x10182E]
    }
}

public func studioDisplayColor(_ rgb: UInt32) -> UIColor {
    UIColor(red: CGFloat((rgb >> 16) & 255) / 255, green: CGFloat((rgb >> 8) & 255) / 255, blue: CGFloat(rgb & 255) / 255, alpha: 1)
}

public func studioRGB(_ color: UIColor) -> UInt32 {
    var r: CGFloat = 0, g: CGFloat = 0, b: CGFloat = 0, a: CGFloat = 0
    guard color.getRed(&r, green: &g, blue: &b, alpha: &a) else { return 0x344D86 }
    func byte(_ value: CGFloat) -> UInt32 { UInt32(max(0, min(255, (value * 255).rounded()))) }
    return (byte(r) << 16) | (byte(g) << 8) | byte(b)
}

public func studioProfileAppearance(accountKey: String) -> StudioProfileAppearance? {
    guard let draft = StudioStore(accountKey: accountKey).saved(), draft.showOnProfile != false else { return nil }
    let name = String(draft.name.prefix(64)).trimmingCharacters(in: .whitespacesAndNewlines)
    var status = "LOCAL PREVIEW"
    if draft.premium { status += " · Premium style" }
    if !draft.emoji.isEmpty { status += " · " + String(draft.emoji.prefix(8)) }
    var details: [String] = []
    if !draft.username.isEmpty { details.append("Sample username: @" + String(draft.username.prefix(64))) }
    if !draft.phone.isEmpty { details.append("Sample number: " + String(draft.phone.prefix(32))) }
    if draft.badge != "None" { details.append("Mock badge: " + String(draft.badge.prefix(32))) }
    details.append("Illustrative Stars: " + String(draft.stars.prefix(24)) + " · TON: " + String(draft.ton.prefix(24)) + " · Rating: " + String(draft.rating.prefix(24)))
    let names = draft.gifts.prefix(50).map { gift in
        gift.artwork + " " + String(gift.title.prefix(64)) + (gift.serial.isEmpty ? "" : " · reference #" + String(gift.serial.prefix(20)))
    }
    return StudioProfileAppearance(name: name, status: status, details: details.joined(separator: "\n"), collectibleNames: names, colors: studioColors(draft))
}

// Import only display palette and public collectible references, without identity or ownership metadata.
@MainActor public func studioReferenceProfileController(accountKey: String, colors: [UInt32]?, collectibles: [(title: String, number: String)], giftsLoaded: Bool) -> UIViewController {
    let count = min(50, collectibles.count)
    let message = giftsLoaded ? "Copy the visible colors and \(count) public collectible reference(s) into your local appearance? Your real name, account and Telegram gifts are unchanged. Existing sample collectibles will be replaced." : "The public gift list is not ready. Open the Gifts tab and try again to include gifts. You can still copy the colors now."
    let alert = UIAlertController(title: "Copy appearance as preview", message: message, preferredStyle: .alert)
    alert.addAction(UIAlertAction(title: "Cancel", style: .cancel))
    alert.addAction(UIAlertAction(title: giftsLoaded ? "Copy appearance" : "Copy colors", style: .default, handler: { _ in
        let store = StudioStore(accountKey: accountKey)
        var draft = store.load()
        // A fresh import does not substitute a different person's name, number or username.
        if store.saved() == nil { draft.name = ""; draft.username = ""; draft.emoji = "" }
        if let colors, colors.count == 2 { draft.copiedColors = colors; draft.theme = "Copied colors" }
        if giftsLoaded {
            draft.gifts = collectibles.prefix(50).map { StudioGift(title: String($0.title.prefix(64)), serial: String($0.number.prefix(20)), artwork: "🎁") }
            draft.referenceCount = count
        }
        draft.showOnProfile = true
        store.save(draft)
    }))
    return alert
}

private struct StudioView: View {
    private let store: StudioStore
    private let onChange: () -> Void
    @State private var draft: StudioDraft
    @State private var committed: StudioDraft
    @State private var giftName = ""
    @State private var giftSerial = ""
    @State private var giftArtwork = "🎁"
    @State private var confirmReset = false

    init(accountKey: String, onChange: @escaping () -> Void) {
        let store = StudioStore(accountKey: accountKey)
        self.store = store
        self.onChange = onChange
        let initial = store.load()
        _draft = State(initialValue: initial)
        _committed = State(initialValue: initial)
    }

    private var palette: [Color] { studioColors(draft).map { Color(studioDisplayColor($0)) } }

    private var preview: some View {
        VStack(spacing: 12) {
            HStack {
                Label("LOCAL PREVIEW", systemImage: "eye")
                    .font(.caption.weight(.semibold))
                Spacer()
                Image(systemName: "sparkles")
            }
            .foregroundColor(.white.opacity(0.9))
            Text(draft.emoji.isEmpty ? "✦" : String(draft.emoji.prefix(8)))
                .font(.system(size: 42))
                .frame(width: 82, height: 82)
                .background(.white.opacity(0.16), in: Circle())
                .accessibilityLabel("Preview avatar")
            Text(draft.name.isEmpty ? "Studio profile" : draft.name).font(.title2.bold()).multilineTextAlignment(.center)
            if draft.premium || draft.badge != "None" {
                HStack(spacing: 8) {
                    if draft.premium { Label("Premium preview", systemImage: "star.fill") }
                    if draft.badge != "None" { Text(draft.badge + " mock badge") }
                }.font(.caption).foregroundColor(.white.opacity(0.9))
            }
            if !draft.username.isEmpty { Text("@" + draft.username.trimmingCharacters(in: CharacterSet(charactersIn: "@"))).font(.subheadline) }
            if !draft.phone.isEmpty { Text(draft.phone).font(.caption) }
            HStack(spacing: 4) {
                metric("Stars", draft.stars)
                metric("TON", draft.ton)
                metric("Rating", draft.rating)
            }
            Text("Illustrative values · not assets or account status")
                .font(.caption2).multilineTextAlignment(.center).foregroundColor(.white.opacity(0.8))
            if !draft.gifts.isEmpty {
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 92), spacing: 8)], spacing: 8) {
                    ForEach(draft.gifts) { gift in
                        VStack(spacing: 6) {
                            Text(gift.artwork).font(.largeTitle)
                            Text(gift.title).font(.caption.weight(.semibold)).lineLimit(2)
                            if !gift.serial.isEmpty { Text("#" + gift.serial).font(.caption2).lineLimit(1) }
                            Text("SAMPLE").font(.caption2.weight(.medium)).opacity(0.75)
                        }
                        .frame(maxWidth: .infinity, minHeight: 104)
                        .padding(6)
                        .background(.white.opacity(0.12), in: RoundedRectangle(cornerRadius: 14))
                    }
                }
            }
        }
        .padding(18)
        .frame(maxWidth: .infinity)
        .foregroundColor(.white)
        .background(LinearGradient(colors: palette, startPoint: .topLeading, endPoint: .bottomTrailing), in: RoundedRectangle(cornerRadius: 22))
    }

    private func metric(_ label: String, _ amount: String) -> some View {
        VStack(spacing: 5) {
            Text(amount.isEmpty ? "0" : amount).font(.headline).lineLimit(1).minimumScaleFactor(0.6)
            Text(label).font(.caption2).opacity(0.8)
        }.frame(maxWidth: .infinity).padding(.vertical, 10)
        .background(.white.opacity(0.12), in: RoundedRectangle(cornerRadius: 12))
    }

    var body: some View {
        Form {
            Section {
                preview.listRowInsets(EdgeInsets()).listRowBackground(Color.clear)
                Text("Save to display this appearance directly in My Profile on this device. It is labeled LOCAL PREVIEW and cannot grant Premium, transfer gifts, verify a username or change balances.")
                    .font(.footnote).foregroundColor(.secondary)
            }
            Section("My Profile appearance") {
                Toggle("Show on My Profile", isOn: Binding(get: { draft.showOnProfile != false }, set: { draft.showOnProfile = $0 }))
                Text("Open another person’s profile and tap Copy appearance as preview to import their visible palette and collectible references.").font(.footnote).foregroundColor(.secondary)
            }
            Section("Identity preview") {
                TextField("Display name", text: $draft.name)
                TextField("Sample username", text: $draft.username).textInputAutocapitalization(.never).autocorrectionDisabled(true)
                TextField("Sample phone number", text: $draft.phone).keyboardType(.phonePad)
                TextField("Avatar / status emoji", text: $draft.emoji)
                Toggle("Premium preview", isOn: $draft.premium)
                Picker("Mock badge", selection: $draft.badge) {
                    ForEach(["None", "Verified", "Creator", "Collector"], id: \.self) { Text($0).tag($0) }
                }
                Picker("Profile theme", selection: $draft.theme) {
                    ForEach(["Midnight", "Amethyst", "Forest", "Rose"] + (draft.copiedColors == nil ? [] : ["Copied colors"]), id: \.self) { Text($0).tag($0) }
                }
            }
            Section("Illustrative balances") {
                TextField("Sample Stars", text: $draft.stars).keyboardType(.numberPad)
                TextField("Sample TON", text: $draft.ton).keyboardType(.decimalPad)
                TextField("Sample rating", text: $draft.rating).keyboardType(.decimalPad)
            }
            Section("Sample collectibles") {
                Menu("Quick add a collectible") {
                    ForEach(["Plush toy", "Crystal", "Butterfly", "Crown", "Star", "Planet"], id: \.self) { name in
                        Button(name) { if draft.gifts.count < 50 { draft.gifts.append(StudioGift(title: name, serial: "", artwork: "🎁")) } }
                    }
                }.disabled(draft.gifts.count >= 50)
                ForEach(draft.gifts) { gift in
                    HStack { Text(gift.artwork); VStack(alignment: .leading) { Text(gift.title); Text(gift.serial.isEmpty ? "No serial" : "Sample #" + gift.serial).font(.caption).foregroundColor(.secondary) }; Spacer() }
                }.onDelete { draft.gifts.remove(atOffsets: $0) }
                TextField("Collectible name", text: $giftName)
                TextField("Sample serial", text: $giftSerial).keyboardType(.numberPad)
                Picker("Artwork", selection: $giftArtwork) {
                    ForEach(["🎁", "💎", "🧸", "🦋", "🌟", "👑", "🪐", "🍀"], id: \.self) { Text($0).tag($0) }
                }
                Button("Add sample collectible") {
                    let name = giftName.trimmingCharacters(in: .whitespacesAndNewlines)
                    guard !name.isEmpty, draft.gifts.count < 50 else { return }
                    draft.gifts.append(StudioGift(title: String(name.prefix(64)), serial: String(giftSerial.prefix(20)), artwork: giftArtwork))
                    giftName = ""; giftSerial = ""
                }.disabled(giftName.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || draft.gifts.count >= 50)
            }
            Section {
                Button("Apply to My Profile") { store.save(draft); committed = draft; onChange() }
                Button("Reset preview", role: .destructive) { confirmReset = true }
                if draft == committed { Label("Saved on this device", systemImage: "checkmark.circle").foregroundColor(.secondary).font(.footnote) }
                else { Text("Unsaved changes").foregroundColor(.secondary).font(.footnote) }
            }
        }
        .alert("Reset local preview?", isPresented: $confirmReset) {
            Button("Reset", role: .destructive) { store.reset(); draft = StudioDraft(); committed = draft; onChange() }
            Button("Cancel", role: .cancel) {}
        } message: { Text("This only removes the mock profile and collectible previews.") }
    }
}

private final class StudioHostController: UIHostingController<StudioView> {
    init(accountKey: String, onChange: @escaping () -> Void) { super.init(rootView: StudioView(accountKey: accountKey, onChange: onChange)) }
    @MainActor required dynamic init?(coder aDecoder: NSCoder) { return nil }
    override func viewDidLoad() {
        super.viewDidLoad()
        title = "Profile Studio"
        navigationItem.rightBarButtonItem = UIBarButtonItem(barButtonSystemItem: .done, target: self, action: #selector(closeStudio))
    }
    @objc private func closeStudio() { dismiss(animated: true) }
}

@MainActor public func profileStudioController(accountKey: String, onChange: @escaping () -> Void = {}) -> UIViewController {
    let navigation = UINavigationController(rootViewController: StudioHostController(accountKey: accountKey, onChange: onChange))
    navigation.modalPresentationStyle = .pageSheet
    return navigation
}
