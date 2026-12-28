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
}

private struct StudioStore {
    let key: String
    init(accountKey: String) { self.key = "studiogram.local.preview.v1." + accountKey }
    func load() -> StudioDraft {
        guard let data = UserDefaults.standard.data(forKey: key), let value = try? JSONDecoder().decode(StudioDraft.self, from: data) else { return StudioDraft() }
        return value
    }
    func save(_ value: StudioDraft) {
        if let data = try? JSONEncoder().encode(value) { UserDefaults.standard.set(data, forKey: key) }
    }
    func reset() { UserDefaults.standard.removeObject(forKey: key) }
}

private struct StudioView: View {
    private let store: StudioStore
    @State private var draft: StudioDraft
    @State private var committed: StudioDraft
    @State private var giftName = ""
    @State private var giftSerial = ""
    @State private var giftArtwork = "🎁"
    @State private var confirmReset = false

    init(accountKey: String) {
        let store = StudioStore(accountKey: accountKey)
        self.store = store
        let initial = store.load()
        _draft = State(initialValue: initial)
        _committed = State(initialValue: initial)
    }

    private var palette: [Color] {
        switch draft.theme {
        case "Amethyst": return [Color(red: 0.12, green: 0.07, blue: 0.27), .purple]
        case "Forest": return [Color(red: 0.02, green: 0.15, blue: 0.12), .teal]
        case "Rose": return [Color(red: 0.28, green: 0.06, blue: 0.15), .pink]
        default: return [Color(red: 0.06, green: 0.09, blue: 0.18), Color(red: 0.15, green: 0.21, blue: 0.38)]
        }
    }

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
                Text("Build a local concept profile. This does not edit your Telegram profile, purchase Premium, send gifts, verify a username or change any wallet balance.")
                    .font(.footnote).foregroundColor(.secondary)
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
                    ForEach(["Midnight", "Amethyst", "Forest", "Rose"], id: \.self) { Text($0).tag($0) }
                }
            }
            Section("Illustrative balances") {
                TextField("Sample Stars", text: $draft.stars).keyboardType(.numberPad)
                TextField("Sample TON", text: $draft.ton).keyboardType(.decimalPad)
                TextField("Sample rating", text: $draft.rating).keyboardType(.decimalPad)
            }
            Section("Sample collectibles") {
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
                Button("Save local preview") { store.save(draft); committed = draft }
                    .disabled(draft == committed)
                Button("Reset preview", role: .destructive) { confirmReset = true }
                if draft == committed { Label("Saved on this device", systemImage: "checkmark.circle").foregroundColor(.secondary).font(.footnote) }
                else { Text("Unsaved changes").foregroundColor(.secondary).font(.footnote) }
            }
        }
        .alert("Reset local preview?", isPresented: $confirmReset) {
            Button("Reset", role: .destructive) { store.reset(); draft = StudioDraft(); committed = draft }
            Button("Cancel", role: .cancel) {}
        } message: { Text("This only removes the mock profile and collectible previews.") }
    }
}

private final class StudioHostController: UIHostingController<StudioView> {
    init(accountKey: String) { super.init(rootView: StudioView(accountKey: accountKey)) }
    @MainActor required dynamic init?(coder aDecoder: NSCoder) { return nil }
    override func viewDidLoad() {
        super.viewDidLoad()
        title = "Profile Studio"
        navigationItem.rightBarButtonItem = UIBarButtonItem(barButtonSystemItem: .done, target: self, action: #selector(closeStudio))
    }
    @objc private func closeStudio() { dismiss(animated: true) }
}

@MainActor public func profileStudioController(accountKey: String) -> UIViewController {
    let navigation = UINavigationController(rootViewController: StudioHostController(accountKey: accountKey))
    navigation.modalPresentationStyle = .pageSheet
    return navigation
}
