using Content.Shared.Preferences;
using Content.Shared.Preferences.Loadouts;

namespace Content.Server.Station.Systems;

public sealed partial class StationSpawningSystem
{
    private void EquipGlobalLoadout(EntityUid entity, HumanoidCharacterProfile? profile)
    {
        if (profile == null)
            return;

        var session = _actors.GetSession(entity);
        var loadout = profile.GetLoadoutOrDefault(HumanoidCharacterProfile.GlobalLoadoutId,
            session, profile.Species, EntityManager, _prototypeManager).Clone();
        if (session != null)
            loadout.EnsureValid(profile, session, IoCManager.Instance!);
        // CMU14: the MC77 roster uses startingGear only, so no role loadout prototypes remain.
        if (!_prototypeManager.TryIndex(loadout.Role, out RoleLoadoutPrototype? roleProto))
            return;

        EquipRoleLoadout(entity, loadout, roleProto);
    }
}
