-- Narrador IA PES 2021 - observador somente leitura do Passo 3.
-- Usa apenas o contexto e a biblioteca match fornecidos pelo Sider.

local m = {}
local last_line = nil
local last_snapshot_second = nil
local last_snapshot_emit = -1
local previous = nil
local schema_dumped = false

local function safe_text(value)
    return tostring(value)
end

local function dump_table(value, depth, seen)
    if type(value) ~= "table" then
        return safe_text(value)
    end
    if depth > 3 then
        return "<max-depth>"
    end
    if seen[value] then
        return "<cycle>"
    end
    seen[value] = true
    local items = {}
    for key, item in pairs(value) do
        items[#items + 1] = string.format(
            "%s[%s]=%s",
            string.rep("  ", depth),
            safe_text(key),
            dump_table(item, depth + 1, seen)
        )
    end
    seen[value] = nil
    return "{\n" .. table.concat(items, "\n") .. "\n" .. string.rep("  ", math.max(0, depth - 1)) .. "}"
end

local function audit_stats_schema(stats)
    if schema_dumped then
        return
    end
    schema_dumped = true
    log("NARRADOR_STATS_SCHEMA_BEGIN")
    log(dump_table(stats, 1, {}))
    log("NARRADOR_STATS_SCHEMA_END")
end

local function emit_event(text)
    log("NARRADOR_EVENT " .. text)
end

local function detect_events(ctx, stats)
    local current = {
        home_score = stats.home_score or 0,
        away_score = stats.away_score or 0,
        period = stats.period or 0,
    }

    if not previous then
        emit_event(string.format(
            '{"event":"match_started","home_team_id":%s,"away_team_id":%s,"period":%d}',
            tostring(ctx.home_team or "null"),
            tostring(ctx.away_team or "null"),
            current.period
        ))
    else
        if current.period ~= previous.period then
            emit_event(string.format(
                '{"event":"period_changed","from":%d,"to":%d}',
                previous.period,
                current.period
            ))
        end
        if current.home_score > previous.home_score then
            emit_event(string.format(
                '{"event":"goal","team_side":"home","team_id":%s,"player_id":null,' ..
                '"home_score":%d,"away_score":%d}',
                tostring(ctx.home_team or "null"),
                current.home_score,
                current.away_score
            ))
        end
        if current.away_score > previous.away_score then
            emit_event(string.format(
                '{"event":"goal","team_side":"away","team_id":%s,"player_id":null,' ..
                '"home_score":%d,"away_score":%d}',
                tostring(ctx.away_team or "null"),
                current.home_score,
                current.away_score
            ))
        end
    end
    previous = current
end

local function json_line(ctx, stats)
    return string.format(
        '{"event":"match_snapshot","home_team_id":%s,"away_team_id":%s,' ..
        '"home_score":%d,"away_score":%d,"period":%d,' ..
        '"clock_minutes":%d,"clock_seconds":%d,"added_minutes":%s}',
        tostring(ctx.home_team or "null"),
        tostring(ctx.away_team or "null"),
        stats.home_score or 0,
        stats.away_score or 0,
        stats.period or 0,
        stats.clock_minutes or 0,
        stats.clock_seconds or 0,
        stats.added_minutes and tostring(stats.added_minutes) or "null"
    )
end

local function capture(ctx)
    local stats = match.stats()
    if not stats then
        return nil, "Aguardando uma partida com estatisticas disponiveis"
    end

    audit_stats_schema(stats)

    local line = json_line(ctx, stats)
    detect_events(ctx, stats)
    local total_seconds = (stats.clock_minutes or 0) * 60 + (stats.clock_seconds or 0)
    local now = os.clock()
    -- Heartbeat frequente: mesmo com o relógio parado, snapshots repetidos
    -- permitem ao aplicativo distinguir pausa de jogo em andamento.
    if last_snapshot_emit < 0 or now - last_snapshot_emit >= 0.5 then
        log("NARRADOR_IA " .. line)
        last_line = line
        last_snapshot_second = total_seconds
        last_snapshot_emit = now
    end

    local added = stats.added_minutes and string.format(" (+%d)", stats.added_minutes) or ""
    local text = string.format(
        "Narrador IA - Passo 3\nCasa ID: %s | Visitante ID: %s\n" ..
        "Placar: %d-%d | Periodo: %d | Relogio: %02d:%02d%s",
        tostring(ctx.home_team or "?"),
        tostring(ctx.away_team or "?"),
        stats.home_score or 0,
        stats.away_score or 0,
        stats.period or 0,
        stats.clock_minutes or 0,
        stats.clock_seconds or 0,
        added
    )
    return line, text
end

function m.overlay_on(ctx)
    local _, text = capture(ctx)
    return text
end

function m.gamepad_input(ctx, inputs)
    capture(ctx)
end

function m.make_key(ctx, filename)
    -- livecpk_make_key continua sendo chamado com o overlay fechado. Assim o
    -- detector não depende do painel do Sider para perceber gols e períodos.
    capture(ctx)
    local lower = filename:lower()
    if lower:find("goal", 1, true)
        or lower:find("celebr", 1, true)
        or lower:find("player", 1, true)
        or lower:find("portrait", 1, true)
        or lower:find("miniface", 1, true) then
        log("NARRADOR_ASSET " .. filename)
    end
end

function m.init(ctx)
    ctx.register("overlay_on", m.overlay_on)
    ctx.register("gamepad_input", m.gamepad_input)
    ctx.register("livecpk_make_key", m.make_key)
    log("NARRADOR_IA modulo de diagnostico carregado")
end

return m
