import Foundation
import UIKit
import SwiftUI
import PhotosUI

// Only cosmetic preferences. No connection to account identity, ownership, or payments.
private struct StudioGift: Codable, Equatable, Identifiable {
    var id = UUID()
    var title: String
    var serial: String
    var artwork: String
    var attributes: Data? = nil
}

private struct StudioDraft: Codable, Equatable {
    var name = ""
    var emoji = ""
    var username = ""
    var phone = ""
    var photoData: Data? = nil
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
    func load() -> StudioDraft {
        var draft = saved() ?? StudioDraft()
        if draft.name == "Studio profile" { draft.name = "" }
        return draft
    }
    func save(_ value: StudioDraft) {
        if let data = try? JSONEncoder().encode(value) { UserDefaults.standard.set(data, forKey: key) }
    }
    func reset() { UserDefaults.standard.removeObject(forKey: key) }
}

public struct StudioProfileAppearance {
    public let name: String
    public let status: String
    public let username: String
    public let phone: String
    public let photoData: Data?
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
    let rawName = draft.name == "Studio profile" ? "" : draft.name
    let name = String(rawName.prefix(64)).trimmingCharacters(in: .whitespacesAndNewlines)
    let username = String(draft.username.prefix(32)).trimmingCharacters(in: .whitespacesAndNewlines)
    let phone = String(draft.phone.prefix(24)).trimmingCharacters(in: .whitespacesAndNewlines)
    let status = "LOCAL PREVIEW" + (draft.emoji.isEmpty ? "" : " · " + String(draft.emoji.prefix(8)))
    return StudioProfileAppearance(
        name: name,
        status: status,
        username: username,
        phone: phone,
        photoData: draft.photoData,
        collectibleNames: draft.gifts.prefix(50).map { String($0.title.prefix(64)) },
        colors: studioColors(draft))
}

// The encoded artwork contains only public display attributes, never complete gift records.
public typealias StudioPublicGiftArtwork = (title: String, number: String, attributes: Data?)

@MainActor public func studioReferenceProfileController(accountKey: String, colors: [UInt32]?, collectibles: [StudioPublicGiftArtwork], giftsLoaded: Bool) -> UIViewController {
    let count = min(50, collectibles.count)
    let message = giftsLoaded ? "Import the visible colors and \(count) public collectible artwork reference(s)? This replaces your local preview collection, not your actual gifts or profile." : "Open the other profile’s Gifts tab first to load its public collectible artwork. You can still copy the colors."
    let alert = UIAlertController(title: "Use profile appearance", message: message, preferredStyle: .alert)
    alert.addAction(UIAlertAction(title: "Cancel", style: .cancel))
    alert.addAction(UIAlertAction(title: giftsLoaded ? "Import" : "Copy colors", style: .default, handler: { _ in
        let store = StudioStore(accountKey: accountKey)
        var draft = store.load()
        if let colors, colors.count == 2 { draft.copiedColors = colors; draft.theme = "Copied colors" }
        if giftsLoaded {
            draft.gifts = collectibles.prefix(50).map {
                StudioGift(title: String($0.title.prefix(64)), serial: String($0.number.prefix(20)), artwork: "🎁", attributes: $0.attributes)
            }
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
    @State private var confirmReset = false
    @State private var giftName = ""
    @State private var giftArtwork = "🎁"
    @State private var pickerItem: PhotosPickerItem?

    init(accountKey: String, onChange: @escaping () -> Void) {
        let store = StudioStore(accountKey: accountKey)
        self.store = store
        self.onChange = onChange
        _draft = State(initialValue: store.load())
    }

    private func commit(_ value: StudioDraft) {
        draft = value
        store.save(value)
        onChange()
    }

    private func field<Value>(_ path: WritableKeyPath<StudioDraft, Value>) -> Binding<Value> {
        Binding(get: { draft[keyPath: path] }, set: { newValue in
            var value = draft
            value[keyPath: path] = newValue
            commit(value)
        })
    }

    private func add(_ name: String, artwork: String) {
        guard draft.gifts.count < 50 else { return }
        var value = draft
        value.gifts.append(StudioGift(title: String(name.prefix(64)), serial: "", artwork: artwork))
        commit(value)
    }

    var body: some View {
        Form {
            Section {
                Toggle("Customize my profile", isOn: Binding(get: { draft.showOnProfile != false }, set: { enabled in var value = draft; value.showOnProfile = enabled; commit(value) }))
                Text("Changes save automatically on this device. Reopen My Profile to refresh Gifts. Collectible previews are not owned or tradable. This is a local view only — nobody else sees it.").font(.footnote).foregroundColor(.secondary)
            }
            Section("Appearance") {
                TextField("Display name", text: field(\.name))
                TextField("@username", text: field(\.username))
                TextField("Phone (display only)", text: field(\.phone))
                TextField("Status emoji (optional)", text: field(\.emoji))
                if let photoData = draft.photoData, let image = UIImage(data: photoData) {
                    HStack {
                        Image(uiImage: image)
                            .resizable()
                            .scaledToFill()
                            .frame(width: 56, height: 56)
                            .clipShape(Circle())
                        Spacer()
                        Button("Remove photo", role: .destructive) {
                            var value = draft
                            value.photoData = nil
                            commit(value)
                        }
                    }
                }
                PhotosPicker(selection: $pickerItem, matching: .images) {
                    Text(draft.photoData == nil ? "Choose profile photo" : "Change profile photo")
                }
                .onChange(of: pickerItem) { item in
                    guard let item else { return }
                    Task {
                        if let data = try? await item.loadTransferable(type: Data.self) {
                            var value = draft
                            value.photoData = data
                            commit(value)
                        }
                        pickerItem = nil
                    }
                }
                Picker("Profile colors", selection: field(\.theme)) {
                    ForEach(["Midnight", "Amethyst", "Forest", "Rose"] + (draft.copiedColors == nil ? [] : ["Copied colors"]), id: \.self) { Text($0).tag($0) }
                }
                HStack(spacing: 0) {
                    ForEach(0..<2, id: \.self) { index in
                        Color(studioDisplayColor(studioColors(draft)[index])).frame(height: 32)
                    }
                }.clipShape(RoundedRectangle(cornerRadius: 10))
            }
            Section("Collectibles") {
                Text("Import public animated artwork from another person's profile using Use appearance. Manually added items use decorative artwork.").font(.footnote).foregroundColor(.secondary)
                Menu("Quick add") {
                    Button("Plush toy") { add("Plush toy", artwork: "🧸") }
                    Button("Crystal") { add("Crystal", artwork: "💎") }
                    Button("Butterfly") { add("Butterfly", artwork: "🦋") }
                    Button("Crown") { add("Crown", artwork: "👑") }
                    Button("Star") { add("Star", artwork: "🌟") }
                    Button("Planet") { add("Planet", artwork: "🪐") }
                }.disabled(draft.gifts.count >= 50)
                ForEach(draft.gifts) { gift in
                    HStack {
                        Text(gift.artwork)
                        VStack(alignment: .leading) {
                            Text(gift.title)
                            Text(gift.attributes == nil ? "Decorative artwork" : "Public artwork reference").font(.caption).foregroundColor(.secondary)
                        }
                        Spacer()
                    }
                }.onDelete { offsets in
                    var value = draft
                    value.gifts.remove(atOffsets: offsets)
                    commit(value)
                }
                TextField("Collectible name", text: $giftName)
                Picker("Artwork", selection: $giftArtwork) {
                    ForEach(["🎁", "💎", "🧸", "🦋", "🌟", "👑", "🪐", "🍀"], id: \.self) { Text($0).tag($0) }
                }
                Button("Add collectible preview") {
                    let name = giftName.trimmingCharacters(in: .whitespacesAndNewlines)
                    guard !name.isEmpty else { return }
                    add(name, artwork: giftArtwork)
                    giftName = ""
                }.disabled(giftName.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || draft.gifts.count >= 50)
            }
            Section {
                Button("Reset appearance", role: .destructive) { confirmReset = true }
            }
        }
        .alert("Reset local appearance?", isPresented: $confirmReset) {
            Button("Reset", role: .destructive) {
                var empty = StudioDraft()
                empty.showOnProfile = false
                draft = empty
                store.reset()
                onChange()
            }
            Button("Cancel", role: .cancel) {}
        } message: { Text("This only removes your cosmetic preferences and collectible previews.") }
    }
}

private final class StudioHostController: UIHostingController<StudioView> {
    init(accountKey: String, onChange: @escaping () -> Void) { super.init(rootView: StudioView(accountKey: accountKey, onChange: onChange)) }
    @MainActor required dynamic init?(coder aDecoder: NSCoder) { return nil }
    override func viewDidLoad() {
        super.viewDidLoad()
        title = "Profile appearance"
        navigationItem.rightBarButtonItem = UIBarButtonItem(barButtonSystemItem: .done, target: self, action: #selector(closeStudio))
    }
    @objc private func closeStudio() { dismiss(animated: true) }
}

@MainActor public func profileStudioController(accountKey: String, onChange: @escaping () -> Void = {}) -> UIViewController {
    let navigation = UINavigationController(rootViewController: StudioHostController(accountKey: accountKey, onChange: onChange))
    navigation.modalPresentationStyle = .pageSheet
    return navigation
}
