using UnityEngine;
using System.Reflection;

// Only interlock the local jets. Stock RCS retains full control of the vessel switch.
[DefaultExecutionOrder(-150)]
public class ModuleRWPortRCS : PartModule
{
    [KSPField(isPersistant = true)] public bool faceLocked;
    [KSPField(isPersistant = true)] public bool restoreEnabled;
    [KSPField(guiActive = true, guiName = "Port jets")] public string status = "Standby";
    private ModuleDockingNode port;
    private AttachNode face;
    private ModuleRCSFX jets;

    public override void OnStart(StartState state)
    {
        base.OnStart(state);
        if (!HighLogic.LoadedSceneIsFlight) return;
        port = part.FindModuleImplementing<ModuleDockingNode>();
        jets = part.FindModuleImplementing<ModuleRCSFX>();
        if (port != null) face = part.FindAttachNode(port.referenceAttachNode);
        FixedUpdate();
    }

    // KSP 1.12.5 samples controls in ModuleRCS.Update, then combines the
    // two vectors in FixedUpdate. Filter only this port's sampled rotation.
    // Do not change saved axis settings, SAS, reaction wheels or vessel input.
    private const BindingFlags Inputs = BindingFlags.Instance | BindingFlags.NonPublic;
    private static readonly FieldInfo linear = typeof(ModuleRCS).GetField("inputLin", Inputs);
    private static readonly FieldInfo rotation = typeof(ModuleRCS).GetField("inputRot", Inputs);
    private static readonly bool supported = linear != null && rotation != null &&
        linear.FieldType == typeof(Vector3) && rotation.FieldType == typeof(Vector3);
    private static readonly object zeroInput = Vector3.zero;

    internal void LateUpdate()
    {
        if (!supported || !HighLogic.LoadedSceneIsFlight || jets == null || !jets.rcsEnabled ||
            faceLocked || part.vessel == null || part.vessel.packed) return;
        var controls = part.vessel.ctrlState;
        if (controls == null || (controls.X == 0 && controls.Y == 0 && controls.Z == 0)) return;
        // Respect KSP's dead zone, precision mode and any disabled translation axes.
        if (((Vector3)linear.GetValue(jets)).sqrMagnitude > 1e-8f)
            rotation.SetValue(jets, zeroInput);
    }

    private void FixedUpdate()
    {
        if (jets == null || port == null || !HighLogic.LoadedSceneIsFlight) return;
        // Do not unlock a saved pair while the docking state machine initializes.
        bool occupied = face != null && face.attachedPart != null;
        if (!occupied && (port.fsm == null || port.fsm.CurrentState == null)) return;
        occupied = occupied || IsDocked(port) || port.fsm.CurrentState == port.st_preattached;
        if (occupied)
        {
            if (!faceLocked) restoreEnabled = jets.rcsEnabled;
            jets.rcsEnabled = false;
            status = "Locked (face occupied)";
        }
        else
        {
            if (faceLocked) jets.rcsEnabled = restoreEnabled;
            status = jets.rcsEnabled ? "Follows vessel RCS" : "Disabled";
        }
        faceLocked = occupied;
    }

    internal static bool IsDocked(ModuleDockingNode node)
    {
        if (node == null || node.fsm == null || node.fsm.CurrentState == null) return false;
        KFSMState state = node.fsm.CurrentState;
        return state == node.st_docked_docker || state == node.st_docked_dockee
            || state == node.st_docker_sameVessel
            || (node.otherNode != null && node.otherNode.otherNode == node
                && node.otherNode.fsm != null && node.otherNode.st_docker_sameVessel != null
                && node.otherNode.fsm.CurrentState == node.otherNode.st_docker_sameVessel);
    }
}
