using Content.Server.CMU14.Ops.ThirdParty;
using Content.Server.GameTicking.Events;
using Content.Server.Ghost.Roles.Components;
using Content.Server.Humanoid.Components;
using Content.Server.Spawners.Components;
using Content.Shared._RMC14.Intel.Tech;
using Content.Shared.CMU14.Threats;
using Content.Shared.CMU14.Util;
using Content.Shared.Humanoid.Prototypes;
using Robust.Server.GameObjects;
using Robust.Shared.Prototypes;
using Robust.Shared.Random;

namespace Content.Server._RMC14.Intel.Tech;

public sealed partial class ServerTechSystem : EntitySystem
{
    [Dependency] private IRobustRandom _random = default!;
    [Dependency] private IComponentFactory _componentFactory = default!;
    [Dependency] private TransformSystem _transform = default!;
    [Dependency] private IPrototypeManager _proto = default!;
    [Dependency] private ThirdPartySystem _thirdParty = default!;

    public override void Initialize()
    {
        base.Initialize();
        SubscribeLocalEvent<TechPartySpawnEvent>(OnTechPartySpawn);
    }

    private void OnTechPartySpawn(TechPartySpawnEvent ev)
    {
        if (string.IsNullOrEmpty(ev.ThirdPartyId))
        {
            Logger.GetSawmill("content").Warning("[ServerTechSystem] Received TechPartySpawnEvent with null/empty ThirdPartyId; ignoring.");
            return;
        }
        TechSystem.ExecuteTechPartySpawn(_proto, ev.ThirdPartyId, proto =>
        {
            if (!_proto.TryIndex(proto.PartySpawn, out var spawnProto))
            {
                Logger.GetSawmill("content").Warning($"[ServerTechSystem] PartySpawn prototype '{proto.PartySpawn}' not found for third party '{proto.ID}'.");
                return;
            }

            // Call the server system to spawn the third party using resolved spawnProto.
            _thirdParty.SpawnThirdParty(proto, spawnProto, false, summoningFaction: ev.Team); // cmu edit: held to the buying faction's ship pad
        });
    }

}
