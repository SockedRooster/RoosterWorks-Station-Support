// Compile alongside ModuleRWPortRCS.cs in isolation.
using System;
namespace UnityEngine {
 public struct Vector3 {
  public float sqrMagnitude;
  public static Vector3 zero;
  public Vector3(float value){sqrMagnitude=value*value;}
 }
 public class DefaultExecutionOrderAttribute:Attribute { public DefaultExecutionOrderAttribute(int order){} } }
public class KSPField:Attribute {public bool isPersistant,guiActive; public string guiName;}
public class HighLogic {public static bool LoadedSceneIsFlight=true;}
public class PartModule {
 public enum StartState {Flight}
 public virtual void OnStart(StartState s){}
 public Part part=new Part();
}
public class Controls {public float X,Y,Z;}
public class Vessel {public Controls ctrlState=new Controls();public bool packed;}
public class Part {
 public Vessel vessel=new Vessel();
 public ModuleDockingNode port=new ModuleDockingNode();
 public ModuleRCSFX jet=new ModuleRCSFX();
 public AttachNode face=new AttachNode();
 public T FindModuleImplementing<T>() {return (T)(typeof(T)==typeof(ModuleRCSFX)?(object)jet:port);}
 public AttachNode FindAttachNode(string id){return id=="top"?face:null;}
}
public class ModuleRCS {
 public bool rcsEnabled=true;
 private UnityEngine.Vector3 inputRot,inputLin;
 public void Sample(float move){inputRot=new UnityEngine.Vector3(1);inputLin=new UnityEngine.Vector3(move);}
 public bool rotating {get{return inputRot.sqrMagnitude>0;}}
 public bool moving {get{return inputLin.sqrMagnitude>0;}}
}
public class ModuleRCSFX:ModuleRCS {}
public class AttachNode {public object attachedPart;}
public class KFSMState {}
public class ModuleDockingNode {
 public string referenceAttachNode="top";
 public ModuleDockingNode otherNode;
 public ModuleDockingNode fsm {get{return this;}}
 public KFSMState CurrentState=new KFSMState(),st_docked_docker=new KFSMState(),st_docked_dockee=new KFSMState(),st_docker_sameVessel=new KFSMState(),st_preattached=new KFSMState();
}
class Test {
 static void Main(){
  var test=new ModuleRWPortRCS();
  test.OnStart(PartModule.StartState.Flight);
  var jets=test.part.jet;
  var ship=test.part.vessel;
  var other=new ModuleRCSFX();
  other.Sample(1);
  foreach(float input in new[]{1f,-1f,.1f,-.1f}){
   foreach(var state in new[]{new Controls{X=input},new Controls{Y=input},new Controls{Z=input},new Controls{X=input,Y=input}}){
    ship.ctrlState=state;
    jets.Sample(input);test.LateUpdate();
    if(jets.rotating||!jets.moving||!other.rotating)throw new Exception("mixed commands");
    jets.Sample(0);test.LateUpdate();
    if(!jets.rotating)throw new Exception("rotation suppressed after release or disabled axis");
    ship.packed=true;jets.Sample(input);test.LateUpdate();ship.packed=false;
    if(!jets.rotating)throw new Exception("packed vessel");
   }
  }
  Console.WriteLine("Port translation priority, rotation recovery and other jets passed");
  foreach(bool manual in new[]{true,false}){
   var m=new ModuleRWPortRCS();
   var p=m.part;
   p.jet.rcsEnabled=manual;
   var d=p.port;
   Action<bool> check=expected=>{
    m.OnStart(PartModule.StartState.Flight);
    if(p.jet.rcsEnabled!=expected)throw new Exception("Unexpected jet state");
   };
   check(manual);
   p.face.attachedPart=new object();check(false);
   p.face.attachedPart=null;check(manual);
   foreach(var state in new[]{d.st_preattached,d.st_docked_docker,d.st_docked_dockee,d.st_docker_sameVessel}){
    d.CurrentState=state;check(false);
    p.jet.rcsEnabled=true;check(false);
    m=new ModuleRWPortRCS{part=p,faceLocked=m.faceLocked,restoreEnabled=m.restoreEnabled};
    d.CurrentState=null;check(false);
    d.CurrentState=state;check(false);
    d.CurrentState=new KFSMState();check(manual);
   }
   d.otherNode=new ModuleDockingNode{otherNode=d};
   d.otherNode.CurrentState=d.otherNode.st_docker_sameVessel;check(false);
   d.otherNode=null;check(manual);
  }
  Console.WriteLine("Face lock, restore, manual disable, reload and same-vessel tests passed");
 }
}
