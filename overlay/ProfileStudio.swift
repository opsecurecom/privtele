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
    var username: String? = nil
    var phone: String? = nil
    var photoData: Data? = nil
    var theme = "Midnight"
    var gifts: [StudioGift] = []
    var showOnProfile: Bool? = true
    var copiedColors: [UInt32]? = nil
    var referenceCount: Int? = nil
    var customColors: [UInt32]? = nil
}

private struct StudioStore {
    let key: String
    private let legacyKey: String
    init(accountKey: String) {
        self.key = "studiogram.profile.appearance.v1." + accountKey
        self.legacyKey = "studiogram.local.preview.v1." + accountKey
    }
    func saved() -> StudioDraft? {
        let defaults = UserDefaults.standard
        if let data = defaults.data(forKey: key) {
            return try? JSONDecoder().decode(StudioDraft.self, from: data)
        }
        guard let data = defaults.data(forKey: legacyKey),
              let value = try? JSONDecoder().decode(StudioDraft.self, from: data) else { return nil }
        defaults.set(data, forKey: key)
        defaults.removeObject(forKey: legacyKey)
        return value
    }
    func load() -> StudioDraft {
        var draft = saved() ?? StudioDraft()
        if draft.name == "Studio profile" { draft.name = "" }
        return draft
    }
    func save(_ value: StudioDraft) {
        if let data = try? JSONEncoder().encode(value) {
            UserDefaults.standard.set(data, forKey: key)
            UserDefaults.standard.removeObject(forKey: legacyKey)
        }
    }
    func reset() {
        UserDefaults.standard.removeObject(forKey: key)
        UserDefaults.standard.removeObject(forKey: legacyKey)
    }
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
    if draft.theme == "Custom colors", let colors = draft.customColors, colors.count == 2 { return colors }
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
    let username = String((draft.username ?? "").prefix(32)).trimmingCharacters(in: .whitespacesAndNewlines)
    let phone = String((draft.phone ?? "").prefix(24)).trimmingCharacters(in: .whitespacesAndNewlines)
    let status = "Custom" + (draft.emoji.isEmpty ? "" : " · " + String(draft.emoji.prefix(8)))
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
public struct StudioPublicProfileLook {
    public let colors: [UInt32]?
    public let artworks: [StudioPublicGiftArtwork]?
    public init(colors: [UInt32]?, artworks: [StudioPublicGiftArtwork]?) {
        self.colors = colors
        self.artworks = artworks
    }
}

private struct StudioView: View {
    private let store: StudioStore
    private let onChange: () -> Void
    private let lookupArtwork: (String, @escaping (StudioPublicGiftArtwork?) -> Void) -> Void
    private let lookupProfile: (String, @escaping (StudioPublicProfileLook?) -> Void) -> Void
    @State private var draft: StudioDraft
    @State private var confirmReset = false
    @State private var giftName = ""
    @State private var giftArtwork = "🎁"
    @State private var showPhotoPicker = false
    @State private var giftReference = ""
    @State private var artworkStatus = ""
    @State private var lookingUp = false
    @State private var paletteUsername = ""
    @State private var paletteStatus = ""
    @State private var lookingUpPalette = false

    init(accountKey: String, onChange: @escaping () -> Void, lookupArtwork: @escaping (String, @escaping (StudioPublicGiftArtwork?) -> Void) -> Void, lookupProfile: @escaping (String, @escaping (StudioPublicProfileLook?) -> Void) -> Void) {
        self.lookupProfile = lookupProfile
        self.lookupArtwork = lookupArtwork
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

    private func colorField(_ index: Int) -> Binding<Color> {
        Binding(get: { Color(studioDisplayColor(studioColors(draft)[index])) }, set: { color in
            var value = draft
            var colors = studioColors(value)
            colors[index] = studioRGB(UIColor(color))
            value.customColors = colors
            value.theme = "Custom colors"
            commit(value)
        })
    }

    private var appearanceSection: some View {
        Section("Appearance") {
            TextField("Display alias", text: field(\.name))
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
            Button(draft.photoData == nil ? "Choose photo for editor" : "Change editor photo") { showPhotoPicker = true }
            Text("For your real profile photo and contact details, use Telegram’s existing Edit Profile controls.").font(.footnote).foregroundColor(.secondary)
            Picker("Profile colors", selection: field(\.theme)) {
                ForEach(["Midnight", "Amethyst", "Forest", "Rose", "Custom colors"] + (draft.copiedColors == nil ? [] : ["Copied colors"]), id: \.self) { Text($0).tag($0) }
            }
            ColorPicker("Center color", selection: colorField(0), supportsOpacity: false)
            ColorPicker("Edge color", selection: colorField(1), supportsOpacity: false)
            TextField("Public @username", text: $paletteUsername).textInputAutocapitalization(.never).autocorrectionDisabled()
            Text("Imports available public colors and collectible art without copying account details or ownership.").font(.footnote).foregroundColor(.secondary)
            Button(lookingUpPalette ? "Importing…" : "Import public appearance") {
                lookingUpPalette = true
                paletteStatus = ""
                lookupProfile(paletteUsername) { look in
                    lookingUpPalette = false
                    guard let look else { paletteStatus = "Public profile unavailable."; return }
                    var value = draft
                    if let colors = look.colors, colors.count == 2 {
                        value.copiedColors = colors
                        value.theme = "Copied colors"
                    }
                    if let artworks = look.artworks {
                        var seen = Set(value.gifts.map { $0.title + "#" + $0.serial })
                        for artwork in artworks where value.gifts.count < 50 {
                            let key = artwork.title + "#" + artwork.number
                            if seen.insert(key).inserted {
                                value.gifts.append(StudioGift(title: String(artwork.title.prefix(64)), serial: String(artwork.number.prefix(20)), artwork: "🎁", attributes: artwork.attributes))
                            }
                        }
                    }
                    commit(value)
                    paletteStatus = look.artworks == nil ? "Colors imported; artwork lookup unavailable." : "Public colors and available collectible artwork imported."
                }
            }.disabled(lookingUpPalette || paletteUsername.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
            if !paletteStatus.isEmpty { Text(paletteStatus).font(.footnote).foregroundColor(.secondary) }
            HStack(spacing: 0) {
                ForEach(0..<2, id: \.self) { index in
                    Color(studioDisplayColor(studioColors(draft)[index])).frame(height: 32)
                }
            }.clipShape(RoundedRectangle(cornerRadius: 10))
        }
    }

    private var collectiblesSection: some View {
        Section("Collectibles") {
            Text("Import public animated artwork using a Telegram collectible link. Artwork references are not owned gifts.").font(.footnote).foregroundColor(.secondary)
            TextField("Collectible link or slug", text: $giftReference).textInputAutocapitalization(.never).autocorrectionDisabled()
            Button(lookingUp ? "Looking up artwork…" : "Import collectible artwork") {
                lookingUp = true
                artworkStatus = ""
                lookupArtwork(giftReference) { reference in
                    lookingUp = false
                    guard let reference else { artworkStatus = "Collectible not found or artwork unavailable."; return }
                    guard draft.gifts.count < 50 else { artworkStatus = "Collection is full."; return }
                    var value = draft
                    value.gifts.append(StudioGift(title: String(reference.title.prefix(64)), serial: String(reference.number.prefix(20)), artwork: "🎁", attributes: reference.attributes))
                    commit(value)
                    giftReference = ""
                    artworkStatus = "Artwork reference added."
                }
            }.disabled(lookingUp || giftReference.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || draft.gifts.count >= 50)
            if !artworkStatus.isEmpty { Text(artworkStatus).font(.footnote).foregroundColor(.secondary) }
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
    }

    var body: some View {
        Form {
            Section {
                Toggle("Customize my profile", isOn: Binding(get: { draft.showOnProfile != false }, set: { enabled in var value = draft; value.showOnProfile = enabled; commit(value) }))
                Text("Changes save automatically on this device. Reopen My Profile to refresh Gifts. Collectible previews are not owned or tradable. Only you can see these customizations.").font(.footnote).foregroundColor(.secondary)
            }
            appearanceSection
            collectiblesSection
            Section {
                Button("Reset appearance", role: .destructive) { confirmReset = true }
            }
        }
        .sheet(isPresented: $showPhotoPicker) {
            StudioPhotoPicker { data in
                showPhotoPicker = false
                if let data { var value = draft; value.photoData = data; commit(value) }
            }
        }
        .alert("Reset custom appearance?", isPresented: $confirmReset) {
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

private struct StudioPhotoPicker: UIViewControllerRepresentable {
    let selected: (Data?) -> Void
    func makeCoordinator() -> Coordinator { Coordinator(selected: selected) }
    func makeUIViewController(context: Context) -> PHPickerViewController {
        var config = PHPickerConfiguration()
        config.filter = .images
        config.selectionLimit = 1
        let controller = PHPickerViewController(configuration: config)
        controller.delegate = context.coordinator
        return controller
    }
    func updateUIViewController(_ controller: PHPickerViewController, context: Context) {}
    final class Coordinator: NSObject, PHPickerViewControllerDelegate {
        let selected: (Data?) -> Void
        init(selected: @escaping (Data?) -> Void) { self.selected = selected }
        func picker(_ picker: PHPickerViewController, didFinishPicking results: [PHPickerResult]) {
            guard let provider = results.first?.itemProvider, provider.canLoadObject(ofClass: UIImage.self) else {
                selected(nil)
                return
            }
            let _ = provider.loadObject(ofClass: UIImage.self) { [selected] object, _ in
                DispatchQueue.main.async {
                    guard let image = object as? UIImage, image.size.width > 0, image.size.height > 0 else { selected(nil); return }
                    let ratio = min(1.0, 512.0 / max(image.size.width, image.size.height))
                    let size = CGSize(width: image.size.width * ratio, height: image.size.height * ratio)
                    let format = UIGraphicsImageRendererFormat()
                    format.scale = 1.0
                    let reduced = UIGraphicsImageRenderer(size: size, format: format).image { _ in image.draw(in: CGRect(origin: .zero, size: size)) }
                    selected(reduced.jpegData(compressionQuality: 0.8))
                }
            }
        }
    }
}

private final class StudioHostController: UIHostingController<StudioView> {
    init(accountKey: String, onChange: @escaping () -> Void, lookupArtwork: @escaping (String, @escaping (StudioPublicGiftArtwork?) -> Void) -> Void, lookupProfile: @escaping (String, @escaping (StudioPublicProfileLook?) -> Void) -> Void) { super.init(rootView: StudioView(accountKey: accountKey, onChange: onChange, lookupArtwork: lookupArtwork, lookupProfile: lookupProfile)) }
    @MainActor required dynamic init?(coder aDecoder: NSCoder) { return nil }
    override func viewDidLoad() {
        super.viewDidLoad()
        title = "Profile appearance"
        navigationItem.rightBarButtonItem = UIBarButtonItem(barButtonSystemItem: .done, target: self, action: #selector(closeStudio))
    }
    @objc private func closeStudio() { dismiss(animated: true) }
}

@MainActor public func profileStudioController(accountKey: String, onChange: @escaping () -> Void = {}, lookupArtwork: @escaping (String, @escaping (StudioPublicGiftArtwork?) -> Void) -> Void = { _, completion in completion(nil) }, lookupProfile: @escaping (String, @escaping (StudioPublicProfileLook?) -> Void) -> Void = { _, completion in completion(nil) }) -> UIViewController {
    let navigation = UINavigationController(rootViewController: StudioHostController(accountKey: accountKey, onChange: onChange, lookupArtwork: lookupArtwork, lookupProfile: lookupProfile))
    navigation.modalPresentationStyle = .pageSheet
    return navigation
}
