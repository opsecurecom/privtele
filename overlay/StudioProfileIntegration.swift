import Foundation
import UIKit
import SwiftSignalKit
import TelegramCore
import AccountContext
import SettingsUI

// This helper reads only the visible public profile palette and displayed collectible references.
// Never copies the peer identity, account context, gift object, keys, or ownership information.
func studioCopyPublicProfile(context: AccountContext, peer: EnginePeer, giftsContext: ProfileGiftsContext?, present: @escaping (UIViewController) -> Void) {
    guard peer.id != context.account.peerId else { return }
    let colors: [UInt32]?
    if let status = peer.emojiStatus, case let .starGift(_, _, _, _, _, inner, outer, _, _) = status.content {
        colors = [UInt32(bitPattern: inner) & 0xFFFFFF, UInt32(bitPattern: outer) & 0xFFFFFF]
    } else if let color = peer.profileColor {
        let palette = context.peerNameColors.getProfile(color)
        colors = [studioRGB(palette.main), studioRGB(palette.secondary ?? palette.main)]
    } else {
        colors = nil
    }
    let accountKey = String(context.account.id.int64)
    let displayName: String
    let username: String
    let phone: String
    if case let .user(user) = peer {
        displayName = user.firstName + (user.lastName.isEmpty ? "" : " " + user.lastName)
        username = user.username ?? ""
        phone = user.phone ?? ""
    } else {
        displayName = peer.debugDisplayTitle
        username = ""
        phone = ""
    }
    let show: ([StudioPublicGiftArtwork], Bool) -> Void = { names, loaded in
        Task { @MainActor in
            present(studioReferenceProfileController(
                accountKey: accountKey,
                colors: colors,
                collectibles: names,
                giftsLoaded: loaded,
                displayName: displayName,
                username: username,
                phone: phone))
        }
    }
    guard let giftsContext else { show([], false); return }
    let _ = (giftsContext.state |> take(1) |> deliverOnMainQueue).startStandalone(next: { state in
        let names: [StudioPublicGiftArtwork] = state.gifts.filter { $0.savedToProfile && !$0.isRefunded }.compactMap { item in
            guard case let .unique(gift) = item.gift else { return nil }
            let artwork = gift.attributes.filter { attribute in
                switch attribute {
                case .model, .pattern, .backdrop: return true
                case .originalInfo: return false
                }
            }
            let encoded = try? JSONEncoder().encode(artwork)
            let payload = encoded.flatMap { $0.count <= 512_000 ? $0 : nil }
            return (title: gift.title, number: String(gift.number), attributes: payload)
        }
        switch state.dataState {
        case .ready: show(Array(names.prefix(50)), true)
        case .loading: show([], false)
        }
    })
}
