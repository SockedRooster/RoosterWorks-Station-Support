using UnityEngine;

// The sleeve belongs to this port and spans only its own attachment planes.
[DefaultExecutionOrder(-100)]
public class ModuleRWServicePassage : PartModule
{
    private ModuleDockingNode port;
    private Transform sleeve;
    [KSPField] public bool dampSquareCapture = false;
    private float nextCaptureReport;
    private ModuleDockingNode indexedPeer;
    private ModuleRWServicePassage peerController;
    private float originalCaptureRange;
    private float ownPull, peerPull, ownTilt, peerTilt;
    private float rollBias;
    private Vector3 targetCorner;

    private void FixedUpdate()
    {
        if (!object.ReferenceEquals(indexedPeer, null) && (indexedPeer == null || port == null ||
            port.otherNode != indexedPeer || port.fsm == null || port.fsm.CurrentState != port.st_acquire ||
            vessel == null || vessel.packed || indexedPeer.vessel == null || indexedPeer.vessel.packed ||
            indexedPeer.vessel == vessel))
            ReleaseIndex();
        if (!dampSquareCapture || port == null || port.fsm == null ||
            port.fsm.CurrentState != port.st_acquire || !HighLogic.LoadedSceneIsFlight) return;
        // Only the acquiring side applies the equal and opposite pair of forces.
        ModuleDockingNode other = port.otherNode;
        if (other == null || other.part == null || other.otherNode != port ||
            other.nodeTransform == null || port.nodeTransform == null) return;
        ModuleRWServicePassage peer = indexedPeer == other ? peerController : null;
        if (peer == null) peer = other.part.FindModuleImplementing<ModuleRWServicePassage>();
        if (peer == null || !peer.dampSquareCapture) return;
        Vessel a = vessel, b = other.vessel;
        if (a == null || b == null || a == b || a.packed || b.packed) return;
        Rigidbody first = part.rb, second = other.part.rb;
        if (first == null || second == null || first.isKinematic || second.isKinematic) return;
        Transform face = port.nodeTransform, target = other.nodeTransform;
        if (indexedPeer != other)
        {
            indexedPeer = other;
            peerController = peer;
            originalCaptureRange = port.captureRange;
            ownPull = port.acquireForce;
            peerPull = other.acquireForce;
            ownTilt = port.acquireTorque;
            peerTilt = other.acquireTorque;
            rollBias = 0f;
            nextCaptureReport = 0f;
            // Choose once per approach so a near-45-degree approach cannot hunt between corners.
            float angle = Vector3.SignedAngle(target.up, Vector3.ProjectOnPlane(face.up, target.forward), target.forward);
            targetCorner = Quaternion.AngleAxis(90f * Mathf.Round(angle / 90f), Vector3.forward) * Vector3.up;
        }
        Vector3 desiredUp = Vector3.ProjectOnPlane(target.TransformDirection(targetCorner), face.forward);
        float roll = Vector3.SignedAngle(face.up, desiredUp, face.forward) * Mathf.Deg2Rad;
        Vector3 velocity = second.GetPointVelocity(target.position) - first.GetPointVelocity(face.position);
        float strength = Mathf.Clamp01(port.acquireForceTweak * 0.01f);
        if (strength <= 0f) rollBias = 0f;
        float massA = (float)a.GetTotalMass(), massB = (float)b.GetTotalMass();
        float reducedMass = massA * massB / Mathf.Max(0.001f, massA + massB);
        float gap = Vector3.Distance(face.position, target.position);
        // Stock attraction peaks just before contact. Ease both sides equally
        // inside 25 cm, leaving the player's acquisition sliders untouched.
        float approach = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(.06f, .25f, gap));
        float pull = Mathf.Lerp(.32f, 1f, approach);
        float tilt = Mathf.Lerp(.55f, 1f, approach);
        port.acquireForce = ownPull * pull;
        other.acquireForce = peerPull * pull;
        port.acquireTorque = ownTilt * tilt;
        other.acquireTorque = peerTilt * tilt;
        // Keep damping independent of the softened spring. Limit the impulse
        // on a small port attached far from a large vessel's center of mass.
        float limit = Mathf.Min(reducedMass, 3f * Mathf.Min(first.mass, second.mass));
        Vector3 force = Vector3.ClampMagnitude(velocity * (5f * limit), 3f * ownPull) * strength;
        first.AddForceAtPosition(force, face.position);
        second.AddForceAtPosition(-force, target.position);
        Vector3 relativeSpin = second.angularVelocity - first.angularVelocity;
        Vector3 spin = Vector3.ProjectOnPlane(relativeSpin, face.forward);
        Vector3 torque = Vector3.ClampMagnitude(spin * (3f * reducedMass), 2f * ownTilt) * strength;
        float relativeRollRate = Vector3.Dot(relativeSpin, face.forward);
        float rollTorque = SquareRollTorque(roll, relativeRollRate, reducedMass, originalCaptureRange,
            ownTilt, gap, Time.fixedDeltaTime * strength, ref rollBias);
        torque += face.forward * (rollTorque * strength);
        port.captureRange = Mathf.Abs(roll) <= 2f * Mathf.Deg2Rad ? originalCaptureRange : 0f;
        first.AddTorque(torque);
        second.AddTorque(-torque);
        if (Time.time >= nextCaptureReport)
        {
            nextCaptureReport = Time.time + 1f;
            Debug.LogFormat("[RWSS square capture] {0}/{1}  gap {2:F3} m  angle {3:F1} deg  face speed {4:F3} m/s  corner error {5:F1} deg",
                part.flightID, other.part.flightID, Vector3.Distance(face.position, target.position),
                Vector3.Angle(face.forward, -target.forward), velocity.magnitude, roll * Mathf.Rad2Deg);
        }
    }

    // Rate-limited quarter-turn alignment. A small integral term overcomes
    // steady opposing torque at contact, and clears immediately on overshoot.
    internal static float SquareRollTorque(float roll, float rate, float mass, float range,
        float torqueLimit, float gap, float dt, ref float bias)
    {
        float radius = Mathf.Clamp((range - .06f) / .03f, .5f, 2f);
        float inertia = Mathf.Max(.01f, mass * radius * radius);
        float cap = 2f * torqueLimit;
        float desired = Mathf.Clamp(2.4f * roll, -.38f, .38f);
        if (gap > range || bias * roll < 0f || Mathf.Abs(roll) < .035f)
            bias = 0f;
        else if (Mathf.Abs(rate) < .06f)
            bias = Mathf.Clamp(bias + inertia * roll * dt * 4f, -.55f * cap, .55f * cap);
        return Mathf.Clamp(inertia * 7f * (desired + rate) + bias, -cap, cap);
    }

    private void ReleaseIndex()
    {
        if (port != null)
        {
            port.captureRange = originalCaptureRange;
            port.acquireForce = ownPull;
            port.acquireTorque = ownTilt;
        }
        if (indexedPeer != null)
        {
            indexedPeer.acquireForce = peerPull;
            indexedPeer.acquireTorque = peerTilt;
        }
        indexedPeer = null;
        peerController = null;
    }

    private void OnDisable()
    {
        if (!object.ReferenceEquals(indexedPeer, null)) ReleaseIndex();
    }

    public override void OnStart(StartState state)
    {
        base.OnStart(state);
        port = part.FindModuleImplementing<ModuleDockingNode>();
        sleeve = part.FindModelTransform("RWSS_DockedPassage");
        Refresh();
    }

    private void LateUpdate()
    {
        Refresh();
    }

    private bool? lastDeployment;
    private void Refresh()
    {
        if (sleeve == null) return;
        bool deployed = HighLogic.LoadedSceneIsFlight && IsDocked(port);
        if (lastDeployment == deployed) return;
        lastDeployment = deployed;
        if (sleeve.gameObject.activeSelf != deployed)
            sleeve.gameObject.SetActive(deployed);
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

    internal static bool FaceOccupied(ModuleDockingNode node, AttachNode face)
    {
        return (face != null && face.attachedPart != null) || IsDocked(node) ||
            (node != null && node.fsm != null && node.st_preattached != null &&
             node.fsm.CurrentState == node.st_preattached);
    }
}

// Uses stock probe control, including the player's CommNet difficulty settings.
public class ModuleRWPortCommand : ModuleCommand
{
    private ModuleDockingNode port;
    private AttachNode face;
    private ModuleSAS sas;
    private ModuleReactionWheel wheel;

    public override void OnStart(StartState state)
    {
        port = part.FindModuleImplementing<ModuleDockingNode>();
        if (port != null) face = part.FindAttachNode(port.referenceAttachNode);
        sas = part.FindModuleImplementing<ModuleSAS>();
        wheel = part.FindModuleImplementing<ModuleReactionWheel>();
        base.OnStart(state);
    }

    [KSPField(isPersistant = true)] public bool portTypeChecked = true;
    [KSPField(guiActive = true, guiName = "Port avionics")]
    public string portMode = "Free";

    private bool Occupied()
    {
        return ModuleRWServicePassage.FaceOccupied(port, face);
    }

    // Reuse one snapshot per vessel. Invalidate on membership changes even
    // during a docking step. Weak keys avoid keeping unloaded craft alive.
    private sealed class Election
    {
        public int frame = -1, count;
        public float step;
        public ModuleRWPortCommand winner;
        public Election() {}
        private readonly System.Collections.Generic.List<Part> members = new System.Collections.Generic.List<Part>();
        private readonly System.Collections.Generic.List<int> sizes = new System.Collections.Generic.List<int>();
        public readonly System.Collections.Generic.List<PartModule> sources = new System.Collections.Generic.List<PartModule>();

        public void Index(Vessel craft)
        {
            bool changed = members.Count != craft.parts.Count;
            for (int i=0; !changed && i<members.Count; ++i)
            {
                Part p = craft.parts[i];
                changed = p != members[i] || sizes[i] != (p == null || p.Modules == null ? 0 : p.Modules.Count);
            }
            if (!changed) return;
            members.Clear();
            sizes.Clear();
            sources.Clear();
            foreach (Part p in craft.parts)
            {
                members.Add(p);
                int size = p == null || p.Modules == null ? 0 : p.Modules.Count;
                sizes.Add(size);
                for (int i=0; i<size; ++i)
                    if (p.Modules[i] is CommNet.ICommNetControlSource) sources.Add(p.Modules[i]);
            }
        }
    }
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Vessel, Election>
        elections = new System.Runtime.CompilerServices.ConditionalWeakTable<Vessel, Election>();

    private bool NeedsBackup()
    {
        Vessel craft = vessel;
        if (!HighLogic.LoadedSceneIsFlight || craft == null || craft.parts == null) return false;
        Election result = elections.GetOrCreateValue(craft);
        int frame = UnityEngine.Time.frameCount;
        float step = UnityEngine.Time.fixedTime;
        if (result.frame != frame || result.step != step || result.count != craft.parts.Count)
        {
            result.Index(craft);
            result.winner = ElectBackup(result);
            result.frame = frame;
            result.step = step;
            result.count = craft.parts.Count;
        }
        return result.winner == this;
    }

    private static ModuleRWPortCommand ElectBackup(Election result)
    {
        // Only read cached control states. Updating another command module here
        // would consume its electricity twice and could recurse into this loop.
        const CommNet.VesselControlState usable =
            CommNet.VesselControlState.Full | CommNet.VesselControlState.Partial;
        ModuleRWPortCommand elected = null;
        foreach (PartModule m in result.sources)
        {
            if (m == null || !m.moduleIsEnabled || !m.isEnabled || !m.enabled) continue;
            var source = m as CommNet.ICommNetControlSource;
            if (source == null) continue;
            var command = m as ModuleCommand;
            if (command != null && command.IsHibernating) continue;
            var other = m as ModuleRWPortCommand;
            if (other != null && other.Occupied())
            {
                // Ignore a previous backup's cached state after docking.
                // Persistent flight IDs keep selection stable across reloads.
                if (elected == null || other.part.flightID < elected.part.flightID ||
                    (other.part.flightID == elected.part.flightID &&
                     other.part.GetInstanceID() < elected.part.GetInstanceID()))
                    elected = other;
            }
            else if ((source.GetControlSourceState() & usable) != 0) return null;
        }
        return elected;
    }

    public override CommNet.VesselControlState UpdateControlSourceState()
    {
        bool occupied = Occupied();
        bool available = !occupied || (moduleIsEnabled && isEnabled && enabled && !IsHibernating && NeedsBackup());
        portMode = !occupied ? "Free" : available ? "Backup" : "Standby";
        if (sas != null) sas.moduleIsEnabled = available;
        if (wheel != null) wheel.moduleIsEnabled = available;
        if (available) return base.UpdateControlSourceState();

        commCapable = false;
        controlSrcStatusText = "Standby (docking face occupied)";
        moduleState = ModuleControlState.NoControlPoint;
        return localVesselControlState = CommNet.VesselControlState.None;
    }
}

// Saved vessels carry their own type. Repair legacy port-only sections before
// CommNetVessel.OnStart excludes debris from the communication network.
[KSPAddon(KSPAddon.Startup.MainMenu, true)]
public sealed class RWPortTypeUpgrade : UnityEngine.MonoBehaviour
{
    private void Awake()
    {
        DontDestroyOnLoad(gameObject);
        GameEvents.onProtoVesselLoad.Add(OnLoadVessel);
    }

    private void OnDestroy()
    {
        GameEvents.onProtoVesselLoad.Remove(OnLoadVessel);
    }

    private void OnLoadVessel(GameEvents.FromToAction<ProtoVessel, ConfigNode> change)
    {
        // The first callback is before deserialization. Only use the second,
        // when the snapshots are complete and the live vessel is not yet built.
        var pv = change.from;
        if (change.to != null || pv == null || pv.vesselType != VesselType.Debris ||
            pv.protoPartSnapshots == null) return;
        bool legacy = false;
        foreach (var part in pv.protoPartSnapshots)
        {
            if (part == null || part.modules == null) continue;
            foreach (var module in part.modules)
            {
                if (module == null) continue;
                if (module.moduleName == "ModuleCommand") return;
                if (module.moduleName != "ModuleRWPortCommand") continue;
                if (module.moduleValues == null || module.moduleValues.HasValue("portTypeChecked")) return;
                legacy = true;
            }
        }
        if (!legacy) return;
        pv.vesselType = VesselType.Probe;
        Debug.Log("[RWSS] Restored legacy port section to Probe before CommNet startup: " + pv.vesselName);
    }
}
