import Foundation
import UIKit
import SwiftSignalKit
import TelegramCore
import AccountContext

// Use the official authenticated read-only collectible lookup. Copy only visual
// attributes, never complete gift records, transaction history, or ownership.
func studioLookupPublicArtwork(context: AccountContext, input: String, completion: @escaping (StudioPublicGiftArtwork?) -> Void) {
    var slug = input.trimmingCharacters(in: .whitespacesAndNewlines)
    if slug.lowercased().hasPrefix("t.me/nft/") { slug = "https://" + slug }
    if let url = URL(string: slug), let host = url.host, host.lowercased() == "t.me", url.pathComponents.count == 3, url.pathComponents[1] == "nft" {
        slug = url.lastPathComponent
    }
    guard !slug.isEmpty, slug.count <= 128, slug.unicodeScalars.allSatisfy({ CharacterSet.alphanumerics.contains($0) || $0 == "-" || $0 == "_" }) else {
        completion(nil)
        return
    }
    let _ = (context.engine.payments.getUniqueStarGift(slug: slug) |> deliverOnMainQueue).startStandalone(next: { gift in
        let artwork = gift.attributes.filter { attribute in
            switch attribute {
            case .model, .pattern, .backdrop: return true
            case .originalInfo: return false
            }
        }
        guard let encoded = try? JSONEncoder().encode(artwork), !artwork.isEmpty, encoded.count <= 512_000 else {
            completion(nil)
            return
        }
        completion((title: gift.title, number: String(gift.number), attributes: encoded))
    }, error: { _ in
        completion(nil)
    })
}

// Public username lookup returns only the visible profile colors.
func studioLookupPublicPalette(context: AccountContext, input: String, completion: @escaping ([UInt32]?) -> Void) {
    let name = input.trimmingCharacters(in: .whitespacesAndNewlines).trimmingCharacters(in: CharacterSet(charactersIn: "@"))
    guard !name.isEmpty, name.count <= 64, name.unicodeScalars.allSatisfy({ CharacterSet.alphanumerics.contains($0) || $0 == "_" }) else {
        completion(nil)
        return
    }
    let _ = (context.engine.peers.resolvePeerByName(name: name, referrer: nil) |> deliverOnMainQueue).startStandalone(next: { result in
        guard case let .result(peer) = result else { return }
        guard let peer else { completion(nil); return }
        if let status = peer.emojiStatus, case let .starGift(_, _, _, _, _, inner, outer, _, _) = status.content {
            completion([UInt32(bitPattern: inner) & 0xFFFFFF, UInt32(bitPattern: outer) & 0xFFFFFF])
        } else if let color = peer.profileColor {
            let palette = context.peerNameColors.getProfile(color)
            completion([studioRGB(palette.main), studioRGB(palette.secondary ?? palette.main)])
        } else {
            completion(nil)
        }
    })
}
