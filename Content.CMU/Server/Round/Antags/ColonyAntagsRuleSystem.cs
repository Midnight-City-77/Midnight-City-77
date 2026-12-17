using System;
using System.Collections.Generic;
using Content.Server.Antag;
using Content.Server.Antag.Components;
using Content.Server.GameTicking.Rules;
using Content.Server.GameTicking.Rules.Components;
using Content.Shared.Antag;
using Content.Shared.CCVar;
using Content.Shared.GameTicking;
using Content.Shared.GameTicking.Components;
using Content.Shared.Random.Helpers;
using Content.Shared.Roles;
using Robust.Server.Player;
using Robust.Shared.Configuration;
using Robust.Shared.IoC;
using Robust.Shared.Player;
using Robust.Shared.Prototypes;
using Robust.Shared.Random;

namespace Content.Server.CMU14.Round.Antags;

public sealed partial class ColonyAntagsRuleSystem : GameRuleSystem<ColonyAntagsRuleComponent>
{
    [Dependency] private IRobustRandom _random = default!;
    [Dependency] private IPrototypeManager _prototypeManager = default!;
    [Dependency] private IConfigurationManager _cfg = default!;
    [Dependency] private IPlayerManager _playerManager = default!;
    [Dependency] private AntagSelectionSystem _antag = default!;
    [Dependency] private AntagPitySystem _pity = default!;

    // Colony antag job restrictions were tied to deleted CMU/RMC jobs. Their
    // prototypes were removed so they cannot roll on MC77 jobs.
    public static readonly Dictionary<string, float> AntagRulePrototypes = new();

    /// <summary>
    /// Rules the antag demand boost never raises, so their weight above is a hard ceiling.
    /// </summary>
    public static readonly HashSet<string> DemandExemptRules = new();

    public static bool IsColonyAntagRule(string protoId)
        => AntagRulePrototypes.ContainsKey(protoId);

    protected override void Added(EntityUid uid, ColonyAntagsRuleComponent component, GameRuleComponent gameRule, GameRuleAddedEvent args)
    {
        base.Added(uid, component, gameRule, args);

        var demand = _cfg.GetCVar(CCVars.AntagDemandEnabled)
            ? ComputeDemand()
            : null;
        var boost = MathF.Max(0f, _cfg.GetCVar(CCVars.AntagDemandBoost));
        var cap = Math.Clamp(_cfg.GetCVar(CCVars.AntagDemandCap), 0f, 1f);

        foreach (var (antag, chance) in AntagRulePrototypes)
        {
            var effective = chance;
            if (demand != null && !DemandExemptRules.Contains(antag))
                effective = MathF.Min(chance + boost * demand.GetValueOrDefault(antag), MathF.Max(chance, cap));

            if (_random.Prob(effective))
                GameTicker.AddGameRule(antag);
        }
    }

    // One demand point is one max weight player whose enabled antag preferences all
    // point at a single rule. Broad preferences spread thin and barely move a coin.
    private Dictionary<string, float> ComputeDemand()
    {
        // Rule -> antag preferences its slots can be filled from.
        var filters = new Dictionary<string, List<ProtoId<AntagPrototype>>>();
        foreach (var rule in AntagRulePrototypes.Keys)
        {
            if (DemandExemptRules.Contains(rule)
                || !_prototypeManager.TryIndex<EntityPrototype>(rule, out var proto)
                || !proto.TryGetComponent<AntagSelectionComponent>(out var selection))
                continue;

            List<ProtoId<AntagPrototype>>? roles = null;
            foreach (var def in selection.Antags)
            {
                if (!_prototypeManager.Resolve(def.Proto, out var spec))
                    continue;

                roles ??= new List<ProtoId<AntagPrototype>>();
                foreach (var pref in spec.PrefRoles)
                {
                    if (!roles.Contains(pref))
                        roles.Add(pref);
                }
            }

            if (roles != null)
                filters[rule] = roles;
        }

        var demand = new Dictionary<string, float>();
        foreach (var session in _playerManager.Sessions)
        {
            // Same ready filter the round's spawn pool is built from.
            if (GameTicker.LobbyEnabled
                && GameTicker.PlayerGameStatuses.GetValueOrDefault(session.UserId) != PlayerGameStatus.ReadyToPlay)
                continue;

            if (!_antag.TryGetValidAntagPreferences(session, out var prefs))
                continue;

            var matched = new List<string>();
            foreach (var (rule, roles) in filters)
            {
                foreach (var role in roles)
                {
                    if (!prefs.Contains(role))
                        continue;

                    matched.Add(rule);
                    break;
                }
            }

            if (matched.Count == 0)
                continue;

            var share = _pity.GetWeight(session) / matched.Count;
            foreach (var rule in matched)
                demand[rule] = demand.GetValueOrDefault(rule) + share;
        }

        return demand;
    }
}
