# TV

## The gap

The TV runs SmartTube on an Android box. Without a Google account, SmartTube keeps subscriptions only on the box, and it has no way to sync with Piped or Invidious. I found no maintained TV app that uses a Piped or Invidious account: Clipious had a TV interface but was archived in January 2026.

## Options

1. **Live with it:** SmartTube stays separate, and you add channels on the TV by hand.
2. **Try LibreTube on the TV:** it installs on Android TV, but it's a phone app and navigating it with a remote is likely to be poor. Worth 10 minutes of testing.
3. **SmartTube fork that syncs with Piped (preferred if 2 fails):**
   - SmartTube is open source ([yuliskov/SmartTube](https://github.com/yuliskov/SmartTube)).
   - The fork would log in to the Piped API, then:
     - read subscriptions (`GET /subscriptions`) to replace or merge the local list
     - subscribe and unsubscribe (`POST /subscribe`, `POST /unsubscribe`)
     - read and add to `Watch later` (`GET /user/playlists`, `GET /playlists/{id}`, `POST /user/playlists/add`)
   - Ads and SponsorBlock stay as they are in SmartTube.
   - The cost is keeping the fork in step with a fast-moving upstream, like the AntennaPod fork.

## Play position (nice to have)

Piped doesn't store watch progress, so each app keeps its own. Syncing it would need a small service on voltaire, for example `video id → position, updated_at` behind a token. LibreTube would also need patching to use it, so leave this until the TV question is settled.
