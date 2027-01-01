// Editor-only. Resolve optional Harmony at runtime so vanilla installs can load the parts.
using System;
using System.Reflection;
using UnityEngine;

[KSPAddon(KSPAddon.Startup.EditorAny, false)]
public sealed class RWStationEditor : MonoBehaviour
{
    static bool patched;
    static Part moving;
    static bool reattaching;
    static FieldInfo parent, ownNode, targetNode, rotation, possible, mode;
    static MethodInfo duplicate, clear, sync;
    static readonly Type editor = typeof(EditorLogic);
    static MethodInfo Method(string name)
    {
        return editor.GetMethod(name, BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public);
    }
    void Start()
    {
        GameEvents.onEditorPartEvent.Add(PartEvent);
        if (patched) return;
        Type harmony = null;
        foreach(var assembly in AppDomain.CurrentDomain.GetAssemblies())
            if(assembly.GetName().Name=="0Harmony") { harmony=assembly.GetType("HarmonyLib.Harmony"); break; }
        if(harmony==null) harmony=Type.GetType("HarmonyLib.Harmony, 0Harmony");
        if (harmony == null) { Debug.Log("[RWSS] Harmony absent, using stock placement."); return; }
        try
        {
            var check=Method("checkAttach");
            var t=check.ReturnType;
            parent=t.GetField("potentialParent"); ownNode=t.GetField("callerPartNode");
            targetNode=t.GetField("otherPartNode"); rotation=t.GetField("rotation");
            possible=t.GetField("possible"); mode=t.GetField("mode");
            duplicate=Method("DuplicatePart"); clear=Method("deleteSymmetryParts"); sync=Method("UpdatePartAndChildren");
            if(parent==null || ownNode==null || targetNode==null || rotation==null || possible==null ||
               mode==null || duplicate==null || clear==null || sync==null) throw new MissingMemberException("KSP editor attachment API");
            var h=Activator.CreateInstance(harmony,"RoosterWorks.StationSupport.Editor");
            var patch=harmony.GetMethod("Patch");
            Type hm=harmony.Assembly.GetType("HarmonyLib.HarmonyMethod");
            foreach(string method in new[]{"checkAttach","createSymmetry","UpdateSymmetry"})
            {
                bool after=method=="checkAttach";
                var hook=typeof(RWStationEditor).GetMethod(after?"Orient":method=="createSymmetry"?"Pair":"MovePair");
                var args=new object[patch.GetParameters().Length];
                args[0]=Method(method);
                args[after?2:1]=Activator.CreateInstance(hm,hook);
                patch.Invoke(h,args);
            }
            patched=true;
            foreach(var assembly in AppDomain.CurrentDomain.GetAssemblies())
            {
                if(assembly.GetName().Name!="B9PartSwitch")continue;
                try { InstallStorage(h,assembly.GetType("B9PartSwitch.PartExtensions")); }
                catch(Exception ex) { Debug.LogError("[RWSS] Storage integration: "+ex); }
                break;
            }
            Debug.Log("[RWSS] Square placement and axial hub pairs enabled. Pickup and copy pose active (v1.1.2).");
        }
        catch(Exception ex) { Debug.LogError("[RWSS] Editor integration: "+ex); }
    }
    // B9 2.21 fires flow events before registering the simulation resource.
    // Stock Part.AddResource creates or refreshes that copy before the live one.
    internal static void InstallStorage(object harmony, Type extensions)
    {
        var target=extensions==null ? null : extensions.GetMethod("AddResource",
            BindingFlags.Static|BindingFlags.Public|BindingFlags.NonPublic,null,
            new[]{typeof(Part),typeof(PartResourceDefinition),typeof(float),typeof(float)},null);
        if(target==null || target.ReturnType!=typeof(PartResource))
        {
            Debug.Log("[RWSS] Unknown B9 resource API, leaving storage unchanged.");
            return;
        }
        var patch=harmony.GetType().GetMethod("Patch");
        var args=new object[patch.GetParameters().Length];
        args[0]=target;
        args[1]=Activator.CreateInstance(patch.GetParameters()[1].ParameterType,
            typeof(RWStationEditor).GetMethod("RegisterStorage"));
        patch.Invoke(harmony,args);
        Debug.Log("[RWSS] Editor storage simulation enabled.");
    }

    static readonly System.Text.RegularExpressions.Regex storageId=new System.Text.RegularExpressions.Regex(
        @"^(?:RW\.(?:Hex|Octo(?:375)?)Support\.(?:Medium|Long|XL)|RWG\.Hub\.\d+|RWR\.(?:(?:Square)?Hub\.\d+|(?:Hex|Octo|Square)\d+\.(?:Short|Medium|Long|XL)))$");

    public static bool RegisterStorage(Part __0,PartResourceDefinition __1,float __2,float __3,ref PartResource __result)
    {
        if(!HighLogic.LoadedSceneIsEditor || __0==null || __1==null ||
           !storageId.IsMatch(Id(__0)) || __0.Resources.Contains(__1.name))return true;
        var node=new ConfigNode("RESOURCE");
        node.AddValue("name",__1.name);
        // KSP 1.12.5 parses both fields with Double.Parse in the current culture.
        node.AddValue("maxAmount",((double)__2).ToString("R"));
        node.AddValue("amount",((double)__3).ToString("R"));
        node.AddValue("flowState","True");
        node.AddValue("isVisible",__1.isVisible);
        node.AddValue("isTweakable",__1.isTweakable);
        node.AddValue("hideFlow","False");
        __result=__0.AddResource(node);
        return __result==null;
    }

    void OnDestroy(){ GameEvents.onEditorPartEvent.Remove(PartEvent); moving=null; }
    static string Id(Part p){return p==null || p.partInfo==null ? "" : p.partInfo.name;}
    static bool Hub(string id)
    {
        return id.StartsWith("RWG.Hub.") || id.StartsWith("RWR.Hub.") || id.StartsWith("RWR.SquareHub.");
    }
    static bool Square(string id)
    {
        return (id.StartsWith("RWR.Square") && !id.StartsWith("RWR.SquareHub.")) || id.StartsWith("RWSD.Docking.");
    }
    static bool End(AttachNode n){return n!=null && (n.id=="top" || n.id=="bottom");}
    // KSP EventData records the delegate target type and rejects static callbacks.
    void PartEvent(ConstructionEventType e,Part p)
    {
        if(e==ConstructionEventType.PartCopied || e==ConstructionEventType.PartPicked)
        {
            // Part.OnCopy links the new root to the source. Read the source
            // before the drag loop reconstructs the pose from editor rotations.
            if(p==null || p!=EditorLogic.SelectedPart)return;
            moving=Square(Id(p)) ? p : null;
            reattaching=true;
            if(p!=null && (Square(Id(p)) || Id(p).StartsWith("RWR.SquareHub.")))
            {
                Part original=p.originalPart;
                bool linked=e==ConstructionEventType.PartCopied && original!=null && Id(original)==Id(p);
                Quaternion pose=linked ? original.transform.rotation : p.transform.rotation;
                Quaternion basis=EditorLogic.VesselRotation*p.initRotation;
                p.attRotation=Quaternion.Inverse(basis)*pose;
                p.attRotation0=basis;
                p.transform.rotation=pose;
                Debug.Log("[RWSS] Square "+e+" "+Id(p)+" original="+linked+" pose="+pose);
            }
            return;
        }
        if(e==ConstructionEventType.PartCreated)
        {
            if(moving!=null && moving==EditorLogic.SelectedPart && p!=moving)return;
            reattaching=false;
            moving=p!=null && p!=EditorLogic.RootPart && p.children.Count==0 && Square(Id(p)) ? p : null;
        }
        else if(p==moving && (e==ConstructionEventType.PartAttached || e==ConstructionEventType.PartDropped ||
            e==ConstructionEventType.PartDeleted)) moving=null;
    }
    // Change only the snap basis. KSP still applies the player's own rotation afterwards.
    public static void Orient(Part __0,object __result)
    {
        if(moving==null || __0!=moving || __result==null || !(bool)possible.GetValue(__result) ||
           (AttachModes)mode.GetValue(__result)!=AttachModes.STACK || !End((AttachNode)ownNode.GetValue(__result)))return;
        Part hub=(Part)parent.GetValue(__result);
        var target=(AttachNode)targetNode.GetValue(__result);
        if(hub==null || target==null)return;
        string id=Id(hub);
        bool squareEnd=(Square(id) && End(target) && !(id.StartsWith("RWR.SquareRound.") && target.id=="top"));
        Quaternion basis=(Quaternion)rotation.GetValue(__result);
        Quaternion q=basis*moving.attRotation;
        Vector3 up=q*Vector3.up;
        Vector3 reference=hub.transform.up;
        if(Mathf.Abs(Vector3.Dot(reference,up))>.99f)reference=hub.transform.forward;
        // Correct only a 45-degree mismatch, leaving fine manual angles intact.
        float angle=Vector3.SignedAngle(q*Vector3.forward,Vector3.ProjectOnPlane(reference,up),up);
        float phase=Mathf.Repeat(angle+45f,90f)-45f;
        if(squareEnd ? Mathf.Abs(phase)>44.9f : Mathf.Abs(phase)<.1f)
        {
            // Use the nearest valid roll to the free-drag orientation when
            // the stack snap adds or subtracts a half-step. Never accumulate
            // corrections in attRotation across preview frames.
            float turn=-45f;
            if(reattaching)
            {
                Quaternion held=EditorLogic.VesselRotation*moving.initRotation*moving.attRotation;
                if(Vector3.Dot(held*Vector3.up,up)>.999f &&
                   Vector3.SignedAngle(q*Vector3.forward,held*Vector3.forward,up)>0)turn=45f;
            }
            rotation.SetValue(__result,Quaternion.AngleAxis(turn,up)*basis);
        }
    }
    static void Place(Part p,Part hub,Part copy)
    {
        Quaternion flip=Quaternion.AngleAxis(180,hub.transform.right);
        copy.SetSymmetryValues(hub.transform.position+flip*(p.transform.position-hub.transform.position),flip*p.transform.rotation);
    }
    public static bool Pair(EditorLogic __instance,int __0,object __1)
    {
        if(__0!=1 || __instance.symmetryMethod!=SymmetryMethod.Radial || __1==null)return true;
        Part p=EditorLogic.SelectedPart;
        Part hub=p==null?null:p.potentialParent;
        if(!Hub(Id(hub)) || hub.symmetryCounterparts.Count!=0 ||
            (AttachModes)mode.GetValue(__1)!=AttachModes.STACK || !End((AttachNode)targetNode.GetValue(__1)))return true;
        var a=hub.FindAttachNode("top");var b=hub.FindAttachNode("bottom");
        if(a==null || b==null || a.attachedPart!=null || b.attachedPart!=null || !(bool)possible.GetValue(__1))return true;
        var copies=p.symmetryCounterparts;
        if(copies.Count!=1 || p.symMethod!=SymmetryMethod.Radial)clear.Invoke(__instance,null);
        p.symMethod=SymmetryMethod.Radial;
        if(copies.Count==0)
        {
            p.OnWillBeCopied(true);
            Part other=(Part)duplicate.Invoke(__instance,new object[]{p});
            p.OnWasCopied(other,true);
            copies.Add(other);
            other.symmetryCounterparts.Clear();
            other.symmetryCounterparts.Add(p);
            other.symMethod=p.symMethod;
            other.OnCopy(p,true);
            other.potentialParent=hub;
            sync.Invoke(__instance,new object[]{p,other,p.symMethod});
        }
        Place(p,hub,copies[0]);
        return false;
    }
    public static bool MovePair(Part __0,int __1,Part __2)
    {
        if(__1!=1 || __0==null || __0.symMethod!=SymmetryMethod.Radial ||
           __0.symmetryCounterparts.Count!=1 || !Hub(Id(__2)))return true;
        var a=__2.FindAttachNode("top");var b=__2.FindAttachNode("bottom");
        Part other=__0.symmetryCounterparts[0];
        if(a==null || b==null || other==null || !((a.attachedPart==__0 && b.attachedPart==other) ||
            (b.attachedPart==__0 && a.attachedPart==other)))return true;
        Place(__0,__2,other);
        return false;
    }
}


