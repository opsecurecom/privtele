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

public func studioHasLocalCollectiblePreviews(accountKey: String) -> Bool {
    return !studioLocalGiftPreviews(UserDefaults.standard.data(forKey: "studiogram.local.preview.v1." + accountKey)).isEmpty
}

// Presentation-only detail sheet for a single preview collectible. Nothing here can
// purchase, transfer, pin or reorder a real gift.
public final class StudioGiftDetailSheet: UIViewController {
    private let item: StudioGiftPreview
    private let ownerName: String

    public init(item: StudioGiftPreview, ownerName: String) {
        self.item = item
        self.ownerName = ownerName
        super.init(nibName: nil, bundle: nil)
        self.modalPresentationStyle = .pageSheet
    }
    public required init?(coder: NSCoder) { return nil }

    public override func viewDidLoad() {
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
        serialLabel.text = item.serial.isEmpty ? "Local collectible preview" : "Serial #\(item.serial)"
        serialLabel.font = .systemFont(ofSize: 13)
        serialLabel.textColor = .secondaryLabel
        serialLabel.textAlignment = .center
        let ownerLabel = UILabel()
        ownerLabel.text = "Owned by \(ownerName) · not yours"
        ownerLabel.font = .systemFont(ofSize: 13)
        ownerLabel.textColor = .secondaryLabel
        ownerLabel.textAlignment = .center
        let stack = UIStackView(arrangedSubviews: [artLabel, titleLabel, serialLabel, ownerLabel])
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
    private var tapTargets: [Int: UITapGestureRecognizer] = [:]
    private var ownerName: String = "you"
    public var onTap: ((StudioGiftPreview) -> Void)?

    public override init(frame: CGRect) {
        super.init(frame: frame)
        self.isUserInteractionEnabled = true
        self.heading.font = UIFont.systemFont(ofSize: 13.0, weight: .semibold)
        self.heading.text = "Collectible previews · not owned"
        self.heading.isAccessibilityElement = true
        self.addSubview(self.heading)
    }

    public required init?(coder: NSCoder) { return nil }

    public func update(context: AccountContext, enabled: Bool, width: CGFloat, sideInset: CGFloat, columns: Int, tileWidth: CGFloat, visibleBounds: CGRect, presentationData: PresentationData, glass: Bool, maxItems: Int = 50, ownerName: String = "you") -> CGFloat {
        self.ownerName = ownerName
        let storedData = enabled ? UserDefaults.standard.data(forKey: "studiogram.local.preview.v1." + String(context.account.id.int64)) : nil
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
            self.tapTargets.removeAll()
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
        for index in self.data.indices {
            let frame = CGRect(x: sideInset + CGFloat(index % columns) * (tileWidth + gap), y: headerHeight + CGFloat(index / columns) * (height + gap), width: tileWidth, height: height)
            guard visibleBounds.insetBy(dx: 0, dy: -height).intersects(frame) else { continue }
            visible.insert(index)
            let item = self.data[index]
            let accent = presentationData.theme.list.itemSecondaryTextColor
            let modelExists = self.attributes[index].contains { if case .model = $0 { return true }; return false }
            let tileFrame = CGRect(x: frame.minX, y: frame.minY, width: frame.width, height: frame.height - 22)
            let tileView: UIView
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
                    tileView = view
                } else {
                    tileView = UIView()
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
                tileView = card
            }
            if self.tapTargets[index] == nil {
                let tap = UITapGestureRecognizer(target: self, action: #selector(handleTap(_:)))
                tileView.isUserInteractionEnabled = true
                tileView.addGestureRecognizer(tap)
                self.tapTargets[index] = tap
            }
            self.tapTargets[index]?.accessibilityValue = "\(index)"
            let label = self.labels[index] ?? UILabel()
            self.labels[index] = label
            if label.superview == nil { self.addSubview(label) }
            label.font = UIFont.systemFont(ofSize: 11, weight: .medium)
            label.textColor = accent
            label.textAlignment = .center
            label.lineBreakMode = .byTruncatingTail
            label.text = "Preview · " + String(item.title.prefix(64))
            label.accessibilityLabel = item.title + ", local collectible preview, not owned"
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
        guard let raw = recognizer.accessibilityValue, let index = Int(raw), index < self.data.count else { return }
        self.onTap?(self.data[index])
    }
}
