# Alias setup (production)

The owner's alias review, copied from the external-sources doc, tab A16 (https://claude.ai/artifact/SfRHn2cB5xfn32iWN3aVtu), as of 2026-12-03. Values are MAL and TMDB genres and themes from production's `source_value` rows; the source of each value is in those rows.

- Alias: the source values mapped to the option (comma-separated); blank = the option has no external alias
- (new) after the option: the option does not exist yet; create it in that category; 太空 (Genre Main), 家庭, 超級英雄, 黑色幽默 (Genre Sub), 有創意, LGBTQ (Label) are also created with the review's scope when missing; any other missing option is skipped and logged
- `溫馨 / 療癒` is one Genre Sub option (the slash is part of its name)
- Scope: the migration sets every listed option's scope to it, existing options included; "Same as Usage" = scope equals Used on
- pending: undecided, leave as is; block: block on the types in From
- Game Genre, Game Theme, Game Mode, Game Platform: no change (IGDB aliases already in production)
- Applied by one idempotent data migration (after the alias source "All" item): aliases and blocks with source All, aliases on the Used on media types; irreversible (rollback = the deploy's dump); dry run approved by the owner: 68 aliases, 13 blocks, 24 new options, 28 scope rewrites; dry-run list in the PR for the owner; runs on a gated deploy the owner approves

## Genre Main (29)

| Alias | → ours | Scope | Used on |
| --- | --- | --- | --- |
| Action & Adventure, Adventure | 冒險 | Same as Usage | Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book |
| Action, Action & Adventure | 動作 | Same as Usage | Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book |
| Comedy | 喜劇 | Same as Usage | Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book |
| Fantasy, Sci-Fi & Fantasy, Urban Fantasy | 奇幻 | Same as Usage | Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book |
| Drama | 戲劇 | Same as Usage | Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book |
| Mystery | 神秘 (new) | Same as Usage | Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book |
| Sci-Fi, Sci-Fi & Fantasy, Science Fiction | 科幻 | Same as Usage | Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book |
| Horror | 恐怖 | Same as Usage | Anime, Anime Movie, Movie, TV Show, Manga |
| Music | 音樂 | Same as Usage | Anime, Anime Movie, Movie, Manga |
| Love Polygon, Love Status Quo, Romance | 戀愛 | Same as Usage | Anime, Anime Movie, Movie, Manga, Book |
| Supernatural | 超自然 | Same as Usage | Anime, Anime Movie, Movie, TV Show, Manga, Book |
| Sports, Team Sports | 運動 | Same as Usage | Anime, Anime Movie, Manga |
| Suspense | 懸疑 | Same as Usage | Anime, Anime Movie, Manga, Book |
| Isekai | 異世界 | Same as Usage | Anime, Anime Movie, Manga, Book |
| Super Power | 超能力 | Same as Usage | Anime, Anime Movie, Manga, Book |
| Space | 太空 | Same as Usage | Anime, Movie |
| Detective | 偵探 | Same as Usage | Anime, Manga |
| Gourmet | 美食 | Same as Usage | Anime, Manga |
| Slice of Life | 日常 | Same as Usage | Anime, Manga, Book |
| Reincarnation | 轉生 | Same as Usage | Anime, Manga, Book |
| Idols (Female) | 偶像 | Same as Usage | Anime |
| Thriller | 驚悚 (new) | Same as Usage | Movie |
|  | 悲傷 | Same as Usage | Anime |
|  | 校園 | Same as Usage | Anime |
|  | 校園戀愛喜劇 | Same as Usage | Anime |
|  | 百合 | Same as Usage | Anime |
|  | 色情 | Same as Usage | Anime |
|  | 黑暗 | Same as Usage | Anime |
|  | 樂團 | Anime |  |

## Genre Sub (40)

| Alias | → ours | Scope | Used on |
| --- | --- | --- | --- |
| Historical, History | 歷史 | Same as Usage | Anime, Anime Movie, Movie, Manga |
| Crime, Organized Crime | 犯罪 (new) | Same as Usage | Anime, Movie, TV Show, Manga |
| Mecha | 機甲 (new) | Same as Usage | Anime, Anime Movie, Manga |
| Mythology | 神話 | Same as Usage | Anime, Anime Movie, Manga |
| School | 學校 (new) | Same as Usage | Anime, Anime Movie, Manga, Book |
| Psychological | 心理 (new) | Same as Usage | Anime, Anime Movie, Manga, Book |
| Military | 軍事 | Same as Usage | Anime, Anime Movie, Manga, Book |
| Delinquents | 不良少年 (new) | Same as Usage | Anime, Manga |
| Samurai | 武士 (new) | Same as Usage | Anime, Manga |
| Martial Arts | 武術 (new) | Same as Usage | Anime, Manga |
| Iyashikei | 溫馨 / 療癒 | Same as Usage | Anime, Manga |
| Survival | 生存 | Same as Usage | Anime, Manga |
| Workplace | 職場 (new) | Same as Usage | Anime, Manga |
| CGDCT | 萌妹 | Same as Usage | Anime, Manga |
| Performing Arts | 表演藝術 (new) | Same as Usage | Anime, Manga |
| Mahou Shoujo | 魔法少女 (new) | Same as Usage | Anime, Manga |
| Girls Love | 百合 | All | Anime, Manga |
| Harem | 後宮 | Same as Usage | Anime, Manga, Book |
| Parody | 惡搞 | Same as Usage | Anime, Manga, Book |
| Video Game | 遊戲 | Same as Usage | Anime, Manga, Book |
| War & Politics | 政治 | Same as Usage | Anime, TV Show |
| War, War & Politics | 戰爭 (new) | Same as Usage | Movie, TV Show |
| Family | 家庭 | Same as Usage | Movie, TV Show, Cartoon |
| Villainess | 惡役千金 (new) | Same as Usage | Anime |
| Racing | 比賽 (new) | Same as Usage | Anime |
| Reverse Harem | 逆後宮 (new) | Same as Usage | Anime |
| Medical | 醫療 (new) | Same as Usage | Anime |
| Western | 西方 (new) | Same as Usage | Movie |
|  | 超級英雄 | Same as Usage | Movie, TV Show |
|  | 中古奇幻 | Same as Usage | Anime |
|  | 勵志 | Same as Usage | Anime |
|  | 悠閒 | Same as Usage | Anime |
|  | 感人 | Same as Usage | Anime |
|  | 樂團 | Same as Usage | Anime |
|  | 熱血 | Same as Usage | Anime |
|  | 純愛 | Same as Usage | Anime |
|  | 青春 | Same as Usage | Anime |
|  | 黨爭 | Same as Usage | Anime |
|  | 輕百合 | All | Anime |
|  | 黑色幽默 | Same as Usage | TV Show |

## Label (37)

| Alias | → ours | Scope | Used on |
| --- | --- | --- | --- |
| Time Travel | 時間穿越 (new) | Same as Usage | Anime, Anime Movie, Manga, Book |
| Gag Humor | 梗 (new) | Same as Usage | Anime, Manga |
| Gore | 血腥 (new) | Same as Usage | Anime, Manga |
| Ecchi | 輕微色情 | Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book, Comic, Game | Anime, Manga, Book |
| Erotica | 擦邊肉番 | Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book, Comic, Game | Anime |
| Pets | 寵物 (new) | Same as Usage | Manga |
|  | NSFW | Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book, Comic, Game | Anime, Manga |
|  | 4:3比例 | Same as Usage | Anime |
|  | 中國動畫 | Same as Usage | Anime |
|  | 吃飯不宜觀看 | Same as Usage | Anime |
|  | 完結篇 | Same as Usage | Anime |
|  | 很多福利 | Same as Usage | Anime |
|  | 有創意 | Same as Usage | Anime |
|  | 韓國原作 | Same as Usage | Anime |
|  | 原創 | Anime, Anime Movie | Anime |
|  | 戰鬥 | Anime, Anime Movie | Anime |
|  | 真人版 | Same as Usage | Movie |
|  | LGBTQ | Same as Usage | TV Show |
|  | 有生之年 | Same as Usage | Manga |
|  | 3A | Same as Usage | Game |
|  | GOTY | Same as Usage | Game |
|  | indie | Same as Usage | Game |
|  | 台灣製作 | Same as Usage | Game |
|  | 多結局 | Same as Usage | Game |
|  | 3D動畫 | Anime |  |
|  | 前情提要 | Anime |  |
|  | 小劇場 | Anime |  |
|  | 打破第4道牆 | Anime |  |
|  | 會跳OP | Anime |  |
|  | 有無修版 | Anime |  |
|  | 泡麵番 | Anime |  |
|  | 腦洞大開 | Anime |  |
|  | 電波 | Anime |  |
|  | 冷門神作 | Anime, Anime Movie |  |
|  | 意識流 | Anime, Anime Movie |  |
|  | 碎片化敘事 | Anime, Anime Movie |  |
|  | 非常規美術 | Anime, Anime Movie |  |

## Pending and blocked

| Value | Decision | From |
| --- | --- | --- |
| Avant Garde | pending | Anime, Anime Movie |
| Anthropomorphic | pending | Anime, Anime Movie, Manga |
| Educational | pending | Anime |
| Magical Sex Shift | pending | Anime |
| Visual Arts | pending | Anime |
| Award Winning | block | Anime, Anime Movie, Manga |
| Otaku Culture | block | Anime, Anime Movie, Manga |
| Showbiz | block | Anime, Anime Movie, Manga |
| Adult Cast | block | Anime, Anime Movie, Manga, Book |
| Childcare | block | Anime, Manga |
| High Stakes Game | block | Anime, Manga |
| Vampire | block | Anime, Manga |
| Strategy Game | block | Anime, Manga, Book |
| Animation | block | Movie, TV Show, Cartoon |
| TV Movie | block | Movie, Cartoon |
| Kids | block | TV Show, Cartoon |
| Combat Sports | block | Anime |
| Crossdressing | block | Anime |
