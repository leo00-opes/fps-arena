"""Internationalisation strings for FPS Arena.

A flat dictionary keyed by a stable identifier maps to ``{"en": ..., "zh": ...}``.
``t(key, lang)`` returns the localised string. Unknown keys fall back to the
key itself (which is always English-readable), so the game never crashes on a
missing translation.
"""

from __future__ import annotations

from typing import Dict

# fmt: off
_STRINGS: Dict[str, Dict[str, str]] = {
    # ---- main menu ----
    "title":              {"en": "FPS ARENA",                         "zh": "FPS 竞技场"},
    "subtitle":           {"en": "Python   /   Pygame   /   PyOpenGL", "zh": "Python   /   Pygame   /   PyOpenGL"},
    "menu_status":        {"en": "LEVEL {level}      BALANCE  ${money}      ARSENAL  {unlocked}/{total}      {save}",
                           "zh": "等级 {level}      余额  ${money}      武器库  {unlocked}/{total}      {save}"},
    "save_found":         {"en": "SAVE FOUND",                        "zh": "有存档"},
    "no_save":            {"en": "NO SAVE",                            "zh": "无存档"},
    "continue":           {"en": "CONTINUE",                           "zh": "继续游戏"},
    "new_game":           {"en": "NEW GAME",                           "zh": "新游戏"},
    "armory":             {"en": "ARMORY",                             "zh": "武器库"},
    "coop_lan":           {"en": "CO-OP LAN",                          "zh": "联机对战"},
    "clear_save":         {"en": "CLEAR SAVE",                         "zh": "清除存档"},
    "settings":           {"en": "SETTINGS",                           "zh": "设置"},
    "quit":               {"en": "QUIT",                               "zh": "退出"},
    "mode":               {"en": "MODE",                               "zh": "模式"},
    "difficulty":         {"en": "DIFFICULTY",                         "zh": "难度"},
    "mode_ffa":           {"en": "FREE FOR ALL",                       "zh": "自由混战"},
    "mode_team":          {"en": "TEAM BATTLE",                        "zh": "团队战斗"},
    "diff_easy":          {"en": "EASY",                               "zh": "简单"},
    "diff_medium":        {"en": "MEDIUM",                             "zh": "中等"},
    "diff_hard":          {"en": "HARD",                               "zh": "困难"},

    # ---- settings panel ----
    "settings_title":     {"en": "SETTINGS",                           "zh": "设置"},
    "language":           {"en": "LANGUAGE",                           "zh": "语言"},
    "lang_english":       {"en": "English",                            "zh": "English"},
    "lang_chinese":       {"en": "中文",                                "zh": "中文"},
    "volume":             {"en": "VOLUME",                             "zh": "音量"},
    "mute":               {"en": "MUTE",                               "zh": "静音"},
    "unmute":             {"en": "UNMUTE",                             "zh": "取消静音"},
    "settings_close":     {"en": "ESC  back",                          "zh": "ESC  返回"},
    "player_name":        {"en": "PLAYER NAME",                        "zh": "玩家名称"},
    "name_hint":          {"en": "CLICK TO EDIT   -   ENTER TO SAVE",  "zh": "点击编辑   -   ENTER 保存"},
    "name_button":        {"en": "NAME: {name}",                       "zh": "名称：{name}"},

    # ---- pause menu ----
    "paused":             {"en": "PAUSED",                             "zh": "已暂停"},
    "esc_resume":         {"en": "ESC  resume",                        "zh": "ESC  继续"},
    "m_main_menu":        {"en": "M  main menu",                       "zh": "M  主菜单"},
    "s_settings":         {"en": "S  settings",                        "zh": "S  设置"},
    "q_quit_save":        {"en": "Q  quit and save",                   "zh": "Q  退出并保存"},
    "lan_paused_hint":    {"en": "LAN match: the world keeps running while paused.",
                           "zh": "联机对战：暂停时世界仍在运行。"},
    "autosave_hint":      {"en": "Progress autosaves every 5 seconds and on exit.",
                           "zh": "进度每 5 秒及退出时自动保存。"},

    # ---- HUD ----
    "money":              {"en": "MONEY",                              "zh": "金钱"},
    "health":             {"en": "HEALTH",                             "zh": "生命"},
    "targets":            {"en": "TARGETS",                            "zh": "目标"},
    "team_score":         {"en": "TEAM SCORE",                         "zh": "队伍得分"},
    "lan_coop":           {"en": "LAN CO-OP",                          "zh": "联机对战"},
    "players":            {"en": "{n} PLAYERS",                        "zh": "{n} 位玩家"},
    "headshots":          {"en": "HEADSHOTS",                          "zh": "爆头"},
    "kills":              {"en": "KILLS",                              "zh": "击杀"},
    "level":              {"en": "LEVEL {level}",                      "zh": "等级 {level}"},
    "xp":                 {"en": "XP {cur} / {needed}",                "zh": "经验 {cur} / {needed}"},
    "auto":               {"en": "AUTO",                               "zh": "自动"},
    "semi":               {"en": "SEMI",                               "zh": "半自动"},
    "reloading":          {"en": "RELOADING",                          "zh": "装弹中"},
    "r_reload":           {"en": "R  reload",                          "zh": "R  装弹"},
    "tab_leaderboard":    {"en": "TAB  LEADERBOARD        B  SHOP",    "zh": "TAB  排行榜        B  武器库"},
    "click_capture":      {"en": "CLICK TO CAPTURE MOUSE",             "zh": "点击以捕获鼠标"},

    # ---- shop ----
    "armory_title":       {"en": "ARMORY",                             "zh": "武器库"},
    "armory_hint":        {"en": "Headshots pay cash. Buy a gun and it equips automatically.",
                           "zh": "爆头可获得赏金。购买武器后自动装备。"},
    "equipped":           {"en": "EQUIPPED",                           "zh": "已装备"},
    "owned":              {"en": "OWNED",                              "zh": "已拥有"},
    "shop_footer":        {"en": "Click a row to buy or equip   -   B / ESC to close",
                           "zh": "点击一行购买或装备   -   B / ESC 关闭"},
    "balance":            {"en": "Balance  ${money}",                  "zh": "余额  ${money}"},

    # ---- death / respawn ----
    "headshot_title":     {"en": "HEADSHOT",                           "zh": "爆头击杀"},
    "eliminated":         {"en": "ELIMINATED",                         "zh": "已被击杀"},
    "by":                 {"en": "{victim}   <   {killer}",            "zh": "{victim}   <   {killer}"},
    "respawning_in":      {"en": "Respawning in {time:.1f}s",          "zh": "{time:.1f} 秒后重生"},
    "balance_kept":       {"en": "Balance kept: ${money}",             "zh": "保留余额: ${money}"},
    "enter_respawn":      {"en": "ENTER  respawn now",                 "zh": "ENTER  立即重生"},

    # ---- notifications ----
    "ntf_welcome":        {"en": "Welcome to FPS Arena",               "zh": "欢迎来到 FPS 竞技场"},
    "ntf_saved":          {"en": "Game saved",                         "zh": "游戏已保存"},
    "ntf_save_failed":    {"en": "Save failed: {error}",               "zh": "保存失败: {error}"},
    "ntf_save_no_persist":{"en": "Save failed - progress will not persist",
                           "zh": "保存失败 - 进度不会保留"},
    "ntf_level_up":       {"en": "LEVEL UP!  You are now level {level}",
                           "zh": "升级！  你现在是 {level} 级"},
    "ntf_headshot":       {"en": "HEADSHOT",                           "zh": "爆头"},
    "ntf_target_down":    {"en": "Target down",                        "zh": "目标已倒下"},
    "ntf_you_killed":     {"en": "{name} eliminated {target}",         "zh": "{name} 淘汰了 {target}"},
    "ntf_you_headshot":   {"en": "{name} headshot {target}   +${reward}",
                           "zh": "{name} 爆头击杀 {target}   +${reward}"},
    "ntf_you_headshot_lan":{"en": "{name} headshot {target}",          "zh": "{name} 爆头击杀 {target}"},
    "ntf_reloaded":       {"en": "Reloaded",                           "zh": "装弹完成"},
    "ntf_respawned":      {"en": "Respawned",                          "zh": "已重生"},
    "ntf_equipped":       {"en": "Equipped {weapon}",                  "zh": "已装备 {weapon}"},
    "ntf_not_enough":     {"en": "Not enough money for {weapon}",      "zh": "金钱不足，无法购买 {weapon}"},
    "ntf_purchased":      {"en": "Purchased {weapon}  (-${price})",    "zh": "已购买 {weapon}  (-${price})"},
    "ntf_weapon_locked":  {"en": "Weapon locked - press B to open the shop",
                           "zh": "武器未解锁 - 按 B 打开武器库"},
    "ntf_lan_disabled":   {"en": "The armoury is disabled in LAN matches",
                           "zh": "联机对战中武器库已禁用"},
    "ntf_disconnected":   {"en": "{name} disconnected",                "zh": "{name} 已断开连接"},
    "ntf_you_eliminated": {"en": "You were eliminated",                "zh": "你已被击杀"},
    "ntf_headshot_by":    {"en": "HEADSHOT   {killer}   >   {victim}", "zh": "爆头   {killer}   >   {victim}"},
    "ntf_eliminated_by":  {"en": "KILLED   {killer}   >   {victim}",   "zh": "击杀   {killer}   >   {victim}"},
    "ntf_npc_headshot":   {"en": "{shooter} headshot {target}",        "zh": "{shooter} 爆头击杀 {target}"},
    "ntf_npc_bought":     {"en": "{name} bought {weapon}",             "zh": "{name} 购买了 {weapon}"},

    # ---- LAN ----
    "lan_host":           {"en": "HOST A GAME",                        "zh": "创建游戏"},
    "lan_join":           {"en": "JOIN A GAME",                        "zh": "加入游戏"},
    "lan_find":           {"en": "FIND LAN GAME",                      "zh": "搜索局域网游戏"},
    "lan_back":           {"en": "BACK",                               "zh": "返回"},
    "lan_enter_ip":       {"en": "Type the host IP, then press ENTER", "zh": "输入主机 IP，然后按 ENTER"},
    "lan_start":          {"en": "START MATCH",                        "zh": "开始比赛"},
    "lan_players_in":     {"en": "{n} players in the arena",           "zh": "{n} 位玩家在场"},
    "lan_connecting":     {"en": "CONNECTING",                         "zh": "连接中"},
    "lan_host_stopped":   {"en": "Hosting stopped",                    "zh": "已停止创建"},
    "lan_started":        {"en": "LAN {mode} STARTED",                 "zh": "联机 {mode} 已开始"},
    "lan_joined":         {"en": "JOINED LAN {mode}",                  "zh": "已加入联机 {mode}"},

    # ---- save management ----
    "save_corrupted":     {"en": "Save file was corrupted - profile reset",
                           "zh": "存档文件已损坏 - 档案已重置"},
    "no_saved_game":      {"en": "No saved game - start a new one",    "zh": "没有存档 - 请开始新游戏"},
    "save_cleared":       {"en": "Save data cleared - profile reset to level 1",
                           "zh": "存档已清除 - 档案重置为 1 级"},
    "clear_save_err":     {"en": "Could not clear save: {error}",      "zh": "无法清除存档: {error}"},

    # ---- leaderboard ----
    "lb_title":           {"en": "LEADERBOARD",                        "zh": "排行榜"},
    "lb_player":          {"en": "PLAYER",                             "zh": "玩家"},
    "lb_kills":           {"en": "KILLS",                              "zh": "击杀"},
    "lb_hs":              {"en": "HS",                                 "zh": "爆头"},
    "lb_bank":            {"en": "BANK",                               "zh": "存款"},

    # ---- confirm dialog ----
    "confirm_no":         {"en": "NO",                                 "zh": "取消"},

    # ---- menu hints ----
    "hint_continue":      {"en": "Press ENTER to continue",            "zh": "按 ENTER 继续游戏"},
    "hint_new":           {"en": "Press ENTER to start a new game",    "zh": "按 ENTER 开始新游戏"},
    "ctrl_move":          {"en": "WASD move    SPACE jump    SHIFT sprint    MOUSE look",
                           "zh": "WASD 移动    SPACE 跳跃    SHIFT 冲刺    鼠标 视角"},
    "ctrl_fire":          {"en": "LMB fire   R reload   1-0 weapons   TAB leaderboard   B armoury   ESC pause",
                           "zh": "左键 射击   R 装弹   1-0 武器   TAB 排行榜   B 武器库   ESC 暂停"},

    # ---- team / HUD extras ----
    "team_blue":          {"en": "BLUE",                               "zh": "蓝队"},
    "team_red":           {"en": "RED",                                "zh": "红队"},
    "hp":                 {"en": "HP",                                 "zh": "生命"},
    "paused_tag":         {"en": "PAUSED",                             "zh": "暂停"},

    # ---- help overlay ----
    "help_move":          {"en": "WASD move   Space jump   Shift sprint   Mouse look   LMB fire",
                           "zh": "WASD 移动   空格 跳跃   Shift 冲刺   鼠标 视角   左键 射击"},
    "help_actions":       {"en": "R reload   1-0 weapons   TAB leaderboard   B shop   F5 save   ESC pause",
                           "zh": "R 装弹   1-0 武器   TAB 排行榜   B 武器库   F5 保存   ESC 暂停"},

    # ---- shop stats ----
    "shop_stats":         {"en": "DMG {damage}   RATE {rate}/s   RECOIL {recoil}   MAG {mag}   {fire}",
                           "zh": "伤害 {damage}   射速 {rate}/s   后坐力 {recoil}   弹匣 {mag}   {fire}"},

    # ---- leaderboard extras ----
    "lb_you":             {"en": "YOU",                                "zh": "你"},
    "lb_you_level":       {"en": "{name}  (YOU, level {level})",       "zh": "{name}  (你，{level} 级)"},
    "lb_vs":              {"en": "vs",                                 "zh": "对"},
    "lb_level_line":      {"en": "LEVEL {level}   -   {mode}   -   {difficulty}   -   TAB to close",
                           "zh": "等级 {level}   -   {mode}   -   {difficulty}   -   TAB 关闭"},

    # ---- LAN extras ----
    "lan_subtitle":       {"en": "Same network  -  host or join a match",
                           "zh": "同一网络  -  创建或加入比赛"},
    "lan_address":        {"en": "Your address:  {ip}:{port}",        "zh": "你的地址：  {ip}:{port}"},
    "lan_menu_help":      {"en": "The host runs the arena and the NPCs. Up to four players.",
                           "zh": "主机运行竞技场和 NPC，最多四名玩家。"},
    "lan_back_menu":      {"en": "BACK TO MENU",                       "zh": "返回主菜单"},
    "lan_menu_keys":      {"en": "H  host       J  join       ESC  back",
                           "zh": "H  创建       J  加入       ESC  返回"},
    "lan_your_ip_value":  {"en": "YOUR IP   {ip}:{port}",              "zh": "你的 IP   {ip}:{port}"},
    "lan_host_help":      {"en": "Clients: CO-OP LAN > JOIN A GAME and enter this IP.",
                           "zh": "客户端：联机对战 > 加入游戏，输入此 IP。"},
    "lan_mode":           {"en": "MODE: {mode}",                       "zh": "模式：{mode}"},
    "lan_stop_hosting":   {"en": "STOP HOSTING",                       "zh": "停止创建"},
    "lan_host_keys":      {"en": "Difficulty: {difficulty}   -   ENTER start   M mode   ESC stop",
                           "zh": "难度：{difficulty}   -   ENTER 开始   M 模式   ESC 停止"},
    "lan_ip_label":       {"en": "HOST IP ADDRESS",                    "zh": "主机 IP 地址"},
    "lan_typing_help":    {"en": "Typing works when the field is shown. Port {port} is used automatically.",
                           "zh": "显示输入框时可直接输入，自动使用端口 {port}。"},
    "lan_connect":        {"en": "CONNECT",                            "zh": "连接"},
    "lan_join_keys":      {"en": "ENTER  connect       TAB  find       ESC  back",
                           "zh": "ENTER  连接       TAB  搜索       ESC  返回"},
    "lan_waiting_host":   {"en": "Waiting for the host to answer.",    "zh": "正在等待主机响应。"},
    "lan_cancel":         {"en": "CANCEL",                             "zh": "取消"},
    "lan_connected":      {"en": "CONNECTED",                          "zh": "已连接"},
    "lan_waiting_start":  {"en": "Waiting for the host to start the match...",
                           "zh": "正在等待主机开始比赛..."},
    "lan_host_mode":      {"en": "HOST MODE: {mode}   -   {difficulty}",
                           "zh": "主机模式：{mode}   -   {difficulty}"},
    "lan_leave":          {"en": "LEAVE LOBBY",                        "zh": "离开大厅"},
    "lan_player_default": {"en": "PLAYER",                             "zh": "玩家"},
    "lan_host_suffix":    {"en": "  (host)",                           "zh": "  （主机）"},
    "lan_players_label":  {"en": "PLAYERS",                            "zh": "玩家"},
    "lan_no_host":        {"en": "No host found - type the IP and press CONNECT",
                           "zh": "未找到主机 - 输入 IP 后按连接"},
    "lan_searching":      {"en": "Searching the local network...",     "zh": "正在搜索局域网..."},
    "lan_enter_ip_msg":   {"en": "Enter the host's IP address",        "zh": "请输入主机 IP 地址"},
    "lan_connecting_to":  {"en": "Connecting to {host}:{port}...",     "zh": "正在连接 {host}:{port}..."},
    "lan_host_error":     {"en": "Could not host on port {port}: {error}",
                           "zh": "无法在端口 {port} 创建主机：{error}"},
    "lan_connect_error":  {"en": "Could not connect: {error}",         "zh": "连接失败：{error}"},
    "lan_no_answer":      {"en": "No answer from the host",            "zh": "主机无响应"},
    "lan_connection_lost": {"en": "Connection to the LAN host was lost",
                            "zh": "与局域网主机的连接已断开"},
    "lan_connected_wait": {"en": "Connected - waiting for the host to start",
                           "zh": "已连接 - 等待主机开始"},
    "lan_host_ended":     {"en": "The LAN host ended the session",     "zh": "局域网主机已结束会话"},
    "lan_player_left":    {"en": "{name} left the lobby",              "zh": "{name} 离开了大厅"},
    "lan_player_joined":  {"en": "{name} joined - {n} players",        "zh": "{name} 已加入 - {n} 位玩家"},
    "lan_cancelled":      {"en": "Connection cancelled",               "zh": "已取消连接"},
    "lan_left_lobby":     {"en": "Left the LAN lobby",                 "zh": "已离开联机大厅"},
    "lan_found":          {"en": "Found {name} @ {ip}  [{mode}, {difficulty}]",
                           "zh": "找到 {name} @ {ip}  [{mode}, {difficulty}]"},
    "lan_hosting_on":     {"en": "Hosting on {ip}:{port}",             "zh": "正在 {ip}:{port} 创建主机"},
    "lan_match_started":  {"en": "The match has already started",       "zh": "比赛已经开始"},
    "lan_lobby_full":     {"en": "The lobby is full",                  "zh": "大厅已满"},
    "lan_refused":        {"en": "Connection refused",                 "zh": "连接被拒绝"},

    # ---- menu messages / confirm ----
    "mode_message":       {"en": "Mode: {mode}",                       "zh": "模式：{mode}"},
    "difficulty_message": {"en": "Difficulty: {difficulty}",           "zh": "难度：{difficulty}"},
    "no_save_clear":      {"en": "No save data to clear",              "zh": "没有可清除的存档"},
    "confirm_new_title":  {"en": "START A NEW GAME?",                  "zh": "开始新游戏？"},
    "confirm_new_line1":  {"en": "Your saved money, weapons, level and XP will be erased.",
                           "zh": "已保存的金钱、武器、等级和经验将被清除。"},
    "confirm_new_line2":  {"en": "A fresh profile is written and the arena starts over.",
                           "zh": "将创建全新档案并重新开始。"},
    "confirm_new_action": {"en": "START NEW GAME",                     "zh": "开始新游戏"},
    "confirm_clear_title": {"en": "CLEAR SAVE DATA?",                  "zh": "清除存档？"},
    "confirm_clear_line1": {"en": "This deletes savegame.json and resets your profile.",
                            "zh": "这将删除 savegame.json 并重置档案。"},
    "confirm_clear_line2": {"en": "Money, weapons, level and XP return to their defaults.",
                            "zh": "金钱、武器、等级和经验将恢复默认值。"},
    "confirm_clear_action": {"en": "CLEAR SAVE",                       "zh": "清除存档"},
}
# fmt: on


def t(key: str, lang: str = "en", **kwargs: object) -> str:
    """Return the localised string for *key*, substituting ``**kwargs``.

    Falls back to the English value, then to the raw key if the key is
    unknown, so the UI always shows something sensible.
    """
    entry = _STRINGS.get(key)
    if entry is None:
        text = key
    else:
        text = entry.get(lang) or entry.get("en") or key
    if kwargs:
        try:
            text = text.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            pass
    return text
