import Foundation
import UIKit
import TelegramCore
import AccountContext
import TelegramPresentationData
import ComponentFlow
import GiftItemComponent

// Read-only display references, intentionally unrelated to owned gift contexts.
private struct StudioGiftPreview: Decodable, Equatable {
    let title: String
    let artwork: String
    let serial: String?
    let attributes: Data?
}

private struct StudioGiftPreviewDraft: Decodable {
    let showOnProfile: Bool?
    let gifts: [StudioGiftPreview]
}

private func studioLocalGiftPreviews(_ storedData: Data?) -> [StudioGiftPreview] {
    guard let data = storedData,
          let draft = try? JSONDecoder().decode(StudioGiftPreviewDraft.self, from: data),
          draft.showOnProfile != false else {
        return []
    }
    return Array(draft.gifts.prefix(50))
}

private func studioAppearanceData(accountKey: String) -> Data? {
    let defaults = UserDefaults.standard
    return defaults.data(forKey: "studiogram.profile.appearance.v1." + accountKey)
        ?? defaults.data(forKey: "studiogram.local.preview.v1." + accountKey)
}

public func studioHasLocalCollectiblePreviews(accountKey: String) -> Bool {
    return !studioLocalGiftPreviews(studioAppearanceData(accountKey: accountKey)).isEmpty
}

// Presentation-only detail sheet for a single preview collectible. Nothing here can
// purchase, transfer, pin or reorder a real gift.
private final class StudioGiftDetailSheet: UIViewController {
    private let item: StudioGiftPreview
    private let attributes: [StarGift.UniqueGift.Attribute]
    private let context: AccountContext
    private let presentationData: PresentationData
    private let artHost = UIView()
    private let animatedArt = ComponentView<Empty>()

    init(item: StudioGiftPreview, attributes: [StarGift.UniqueGift.Attribute], context: AccountContext, presentationData: PresentationData) {
        self.item = item
        self.attributes = attributes
        self.context = context
        self.presentationData = presentationData
        super.init(nibName: nil, bundle: nil)
        self.modalPresentationStyle = .pageSheet
    }
    required init?(coder: NSCoder) { return nil }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground
        let titleLabel = UILabel()
        titleLabel.text = item.title
        titleLabel.font = .systemFont(ofSize: 20, weight: .semibold)
        titleLabel.textAlignment = .center
        let artLabel = UILabel()
        artLabel.text = String(item.artwork.prefix(8))
        artLabel.font = .systemFont(ofSize: 96)
        artLabel.textAlignment = .center
        let serialLabel = UILabel()
        serialLabel.text = item.serial.map { $0.isEmpty ? "Decorative artwork" : "#\($0)" } ?? "Decorative artwork"
        serialLabel.font = .systemFont(ofSize: 13)
        serialLabel.textColor = .secondaryLabel
        serialLabel.textAlignment = .center
        let ownerLabel = UILabel()
        ownerLabel.text = "Artwork reference · not owned"
        ownerLabel.font = .systemFont(ofSize: 13)
        ownerLabel.textColor = .secondaryLabel
        ownerLabel.textAlignment = .center
        let hasModel = self.attributes.contains { if case .model = $0 { return true }; return false }
        let artworkView: UIView
        if hasModel {
            self.artHost.widthAnchor.constraint(equalToConstant: 210).isActive = true
            self.artHost.heightAnchor.constraint(equalToConstant: 210).isActive = true
            self.artHost.isUserInteractionEnabled = false
            artworkView = self.artHost
        } else {
            artworkView = artLabel
        }
        let stack = UIStackView(arrangedSubviews: [artworkView, titleLabel, serialLabel, ownerLabel])
        stack.alignment = .center
        stack.axis = .vertical
        stack.spacing = 8
        stack.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(stack)
        NSLayoutConstraint.activate([
            stack.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            stack.centerYAnchor.constraint(equalTo: view.centerYAnchor),
            stack.leadingAnchor.constraint(greaterThanOrEqualTo: view.leadingAnchor, constant: 24),
            stack.trailingAnchor.constraint(lessThanOrEqualTo: view.trailingAnchor, constant: -24)
        ])
        let close = UIButton(type: .system)
        close.setTitle("Close", for: .normal)
        close.addTarget(self, action: #selector(dismissSheet), for: .touchUpInside)
        close.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(close)
        NSLayoutConstraint.activate([
            close.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.bottomAnchor, constant: -16),
            close.centerXAnchor.constraint(equalTo: view.centerXAnchor)
        ])
    }
    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        guard artHost.superview != nil, artHost.bounds.width > 0 else { return }
        let _ = animatedArt.update(
            transition: .immediate,
            component: AnyComponent(GiftItemComponent(
                context: context,
                style: .glass,
                theme: presentationData.theme,
                strings: presentationData.strings,
                subject: .preview(attributes: attributes, rarity: nil),
                mode: .profile,
                allowAnimations: !UIAccessibility.isReduceMotionEnabled,
                glassBackground: true
            )),
            environment: {},
            containerSize: artHost.bounds.size
        )
        if let art = animatedArt.view {
            if art.superview == nil { artHost.addSubview(art) }
            art.frame = artHost.bounds
            art.isUserInteractionEnabled = false
        }
    }

    @objc private func dismissSheet() { dismiss(animated: true) }
}

// A presentation-only section. Native preview subjects never carry gift IDs,
// owners, slugs, prices, or callbacks for purchase/transfer/pin/reorder.
public final class StudioGiftPreviewGrid: UIView {
    private let heading = UILabel()
    private var data: [StudioGiftPreview] = []
    private var storedData: Data?
    private var attributes: [[StarGift.UniqueGift.Attribute]] = []
    private var nativeTiles: [Int: ComponentView<Empty>] = [:]
    private var fallbackTiles: [Int: UIView] = [:]
    private var labels: [Int: UILabel] = [:]
    private var visibleFrames: [Int: CGRect] = [:]
    private var detailContext: AccountContext?
    private var detailPresentationData: PresentationData?
    public var presentDetail: ((UIViewController) -> Void)?

    public override init(frame: CGRect) {
        super.init(frame: frame)
        self.isUserInteractionEnabled = true
        let tap = UITapGestureRecognizer(target: self, action: #selector(handleTap(_:)))
        tap.cancelsTouchesInView = false
        self.addGestureRecognizer(tap)
        self.heading.font = UIFont.systemFont(ofSize: 13.0, weight: .semibold)
        self.heading.text = "Artwork collection · not owned"
        self.heading.isAccessibilityElement = true
        self.addSubview(self.heading)
    }

    public required init?(coder: NSCoder) { return nil }

    public func update(context: AccountContext, enabled: Bool, width: CGFloat, sideInset: CGFloat, columns: Int, tileWidth: CGFloat, visibleBounds: CGRect, presentationData: PresentationData, glass: Bool, maxItems: Int = 50) -> CGFloat {
        self.detailContext = context
        self.detailPresentationData = presentationData
        let storedData = enabled ? studioAppearanceData(accountKey: String(context.account.id.int64)) : nil
        if storedData != self.storedData {
            self.storedData = storedData
            let next = Array(studioLocalGiftPreviews(storedData).prefix(max(0, min(50, maxItems))))
            self.data = next
            self.attributes = next.map { item in
                guard let payload = item.attributes, payload.count <= 512_000,
                      let decoded = try? JSONDecoder().decode([StarGift.UniqueGift.Attribute].self, from: payload) else { return [] }
                return decoded.filter { attribute in
                    switch attribute {
                    case .model, .pattern, .backdrop: return true
                    case .originalInfo: return false
                    }
                }
            }
            for tile in self.nativeTiles.values { tile.view?.removeFromSuperview() }
            for tile in self.fallbackTiles.values { tile.removeFromSuperview() }
            for label in self.labels.values { label.removeFromSuperview() }
            self.nativeTiles.removeAll()
            self.fallbackTiles.removeAll()
            self.labels.removeAll()
            self.visibleFrames.removeAll()
        }
        guard !self.data.isEmpty, tileWidth > 35.0 else {
            self.isHidden = true
            return 0.0
        }
        self.isHidden = false
        self.heading.textColor = presentationData.theme.list.itemSecondaryTextColor
        self.heading.frame = CGRect(x: sideInset, y: 1, width: max(1.0, width - sideInset * 2.0), height: 23)
        let columns = max(1, columns)
        let gap: CGFloat = 10
        let headerHeight: CGFloat = 30
        let height = max(112.0, tileWidth + 18.0)
        var visible = Set<Int>()
        self.visibleFrames.removeAll()
        for index in self.data.indices {
            let frame = CGRect(x: sideInset + CGFloat(index % columns) * (tileWidth + gap), y: headerHeight + CGFloat(index / columns) * (height + gap), width: tileWidth, height: height)
            guard visibleBounds.insetBy(dx: 0, dy: -height).intersects(frame) else { continue }
            visible.insert(index)
            let item = self.data[index]
            let accent = presentationData.theme.list.itemSecondaryTextColor
            let modelExists = self.attributes[index].contains { if case .model = $0 { return true }; return false }
            let tileFrame = CGRect(x: frame.minX, y: frame.minY, width: frame.width, height: frame.height - 22)
            if modelExists {
                let tile = self.nativeTiles[index] ?? ComponentView<Empty>()
                self.nativeTiles[index] = tile
                let _ = tile.update(
                    transition: .immediate,
                    component: AnyComponent(GiftItemComponent(
                        context: context,
                        style: .glass,
                        theme: presentationData.theme,
                        strings: presentationData.strings,
                        subject: .preview(attributes: self.attributes[index], rarity: nil),
                        mode: .profile,
                        allowAnimations: !UIAccessibility.isReduceMotionEnabled,
                        glassBackground: glass
                    )),
                    environment: {},
                    containerSize: tileFrame.size
                )
                if let view = tile.view {
                    if view.superview == nil { self.addSubview(view) }
                    view.frame = tileFrame
                    view.isUserInteractionEnabled = false
                    view.isAccessibilityElement = false

                }
            } else {
                let card: UIView
                if let current = self.fallbackTiles[index] {
                    card = current
                } else {
                    card = UIView()
                    card.layer.cornerRadius = 16
                    card.layer.borderWidth = 1
                    let icon = UILabel()
                    icon.text = String(item.artwork.prefix(8))
                    icon.textAlignment = .center
                    icon.font = UIFont.systemFont(ofSize: 40)
                    icon.autoresizingMask = [.flexibleWidth, .flexibleHeight]
                    card.addSubview(icon)
                    icon.frame = card.bounds
                    if !UIAccessibility.isReduceMotionEnabled {
                        let float = CABasicAnimation(keyPath: "transform.translation.y")
                        float.fromValue = -2
                        float.toValue = 2
                        float.duration = 1.6
                        float.autoreverses = true
                        float.repeatCount = .infinity
                        icon.layer.add(float, forKey: "studioFloat")
                    }
                    self.fallbackTiles[index] = card
                    self.addSubview(card)
                }
                card.frame = tileFrame
                card.backgroundColor = accent.withAlphaComponent(0.10)
                card.layer.borderColor = accent.withAlphaComponent(0.24).cgColor
            }
            self.visibleFrames[index] = frame
            let label = self.labels[index] ?? UILabel()
            self.labels[index] = label
            if label.superview == nil { self.addSubview(label) }
            label.font = UIFont.systemFont(ofSize: 11, weight: .medium)
            label.textColor = accent
            label.textAlignment = .center
            label.lineBreakMode = .byTruncatingTail
            label.text = String(item.title.prefix(64))
            if let serial = item.serial, !serial.isEmpty, modelExists {
                label.text = String(item.title.prefix(64)) + " #" + String(serial.prefix(20))
            }
            label.accessibilityLabel = item.title + ", collectible artwork reference, not owned"
            label.frame = CGRect(x: frame.minX, y: tileFrame.maxY, width: frame.width, height: 22)
        }
        for index in Array(self.nativeTiles.keys) where !visible.contains(index) {
            self.nativeTiles.removeValue(forKey: index)?.view?.removeFromSuperview()
        }
        for index in Array(self.fallbackTiles.keys) where !visible.contains(index) {
            self.fallbackTiles.removeValue(forKey: index)?.removeFromSuperview()
        }
        for index in Array(self.labels.keys) where !visible.contains(index) {
            self.labels.removeValue(forKey: index)?.removeFromSuperview()
        }
        let rows = (self.data.count + columns - 1) / columns
        return headerHeight + CGFloat(rows) * (height + gap) + 10
    }

    @objc private func handleTap(_ recognizer: UITapGestureRecognizer) {
        let point = recognizer.location(in: self)
        guard let index = self.visibleFrames.first(where: { $0.value.contains(point) })?.key, self.data.indices.contains(index) else { return }
        guard let context = self.detailContext, let presentation = self.detailPresentationData, self.attributes.indices.contains(index) else { return }
        self.presentDetail?(StudioGiftDetailSheet(item: self.data[index], attributes: self.attributes[index], context: context, presentationData: presentation))
    }
}
