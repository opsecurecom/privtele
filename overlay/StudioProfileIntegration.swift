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

// Copy public cosmetic attributes only. Do not copy identity, account flags or
// owned-gift records. Use the same public profile data source as Telegram's Gifts pane.
func studioLookupPublicProfile(context: AccountContext, input: String, completion: @escaping (StudioPublicProfileLook?) -> Void) {
    let name = input.trimmingCharacters(in: .whitespacesAndNewlines).trimmingCharacters(in: CharacterSet(charactersIn: "@"))
    guard !name.isEmpty, name.count <= 64, name.unicodeScalars.allSatisfy({ CharacterSet.alphanumerics.contains($0) || $0 == "_" }) else {
        completion(nil)
        return
    }

    let _ = (context.engine.peers.resolvePeerByName(name: name, referrer: nil)
    |> filter { result in if case .result = result { return true }; return false }
    |> take(1)
    |> deliverOnMainQueue).startStandalone(next: { result in
        guard case let .result(peer) = result, let peer, peer.id != context.account.peerId else {
            completion(nil)
            return
        }
        let colors: [UInt32]?
        if let status = peer.emojiStatus, case let .starGift(_, _, _, _, _, inner, outer, _, _) = status.content {
            colors = [UInt32(bitPattern: inner) & 0xFFFFFF, UInt32(bitPattern: outer) & 0xFFFFFF]
        } else if let color = peer.profileColor {
            let palette = context.peerNameColors.getProfile(color)
            colors = [studioRGB(palette.main), studioRGB(palette.secondary ?? palette.main)]
        } else {
            colors = nil
        }
        let publicGifts = ProfileGiftsContext(account: context.account, peerId: peer.id, filter: [.unique, .displayed], limit: 50)
        let _ = (publicGifts.state
        |> filter { state in
            if case .ready = state.dataState { return state.count != nil }
            return false
        }
        |> take(1)
        |> map { state -> StudioPublicProfileLook? in
            // Retain the read-only context for the duration of this lookup.
            withExtendedLifetime(publicGifts) {}
            let artwork: [StudioPublicGiftArtwork] = state.filteredGifts.prefix(50).compactMap { entry in
                guard entry.savedToProfile, !entry.isRefunded, case let .unique(gift) = entry.gift else { return nil }
                let visual = gift.attributes.filter { attribute in
                    switch attribute {
                    case .model, .pattern, .backdrop: return true
                    case .originalInfo: return false
                    }
                }
                guard !visual.isEmpty, let data = try? JSONEncoder().encode(visual), data.count <= 512_000 else { return nil }
                return (title: gift.title, number: String(gift.number), attributes: data)
            }
            return StudioPublicProfileLook(colors: colors, artworks: artwork)
        }
        |> timeout(12.0, queue: Queue.mainQueue(), alternate: .single(StudioPublicProfileLook(colors: colors, artworks: nil)))
        |> deliverOnMainQueue).startStandalone(next: completion)
    })
}
