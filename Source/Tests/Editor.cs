using System;
using System.Collections.Generic;
using UnityEngine;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;
namespace UnityEngine {
 public class MonoBehaviour{}
 public class Debug {public static void Log(string s){if(!s.Contains("pickup"))Console.WriteLine(s);} public static void LogError(string s){throw new Exception(s);}}
 public struct Vector3 {
  public V v;
  public Vector3(V x){v=x;}
  public static Vector3 up=new Vector3(V.UnitY),forward=new Vector3(V.UnitZ);
  public static Vector3 operator +(Vector3 x,Vector3 y){return new Vector3(x.v+y.v);}
  public static Vector3 operator -(Vector3 x,Vector3 y){return new Vector3(x.v-y.v);}
  public static float Dot(Vector3 a,Vector3 b){return V.Dot(a.v,b.v);}
  public static Vector3 ProjectOnPlane(Vector3 a,Vector3 n){return new Vector3(a.v-n.v*Dot(a,n));}
  public static float SignedAngle(Vector3 a,Vector3 b,Vector3 n){return (float)(Math.Atan2(V.Dot(V.Cross(a.v,b.v),n.v),Dot(a,b))*180/Math.PI);}
 }
 public struct Quaternion {
  public Q q;
  public static Quaternion Inverse(Quaternion v){return new Quaternion(Q.Inverse(v.q));}
  public Quaternion(Q v){q=v;}
  public static Quaternion AngleAxis(float x,Vector3 axis){return new Quaternion(Q.CreateFromAxisAngle(axis.v,x*(float)Math.PI/180));}
  public static Quaternion operator *(Quaternion a,Quaternion b){return new Quaternion(a.q*b.q);}
  public static Vector3 operator *(Quaternion a,Vector3 b){return new Vector3(V.Transform(b.v,a.q));}
 }
 public class Mathf {public static float Abs(float a){return Math.Abs(a);}public static float Repeat(float a,float b){return a-(float)Math.Floor(a/b)*b;}}
}
public class KSPAddon:Attribute {public enum Startup{EditorAny}public KSPAddon(Startup s,bool b){}}
public enum ConstructionEventType{PartCreated,PartCopied,PartPicked,PartDeleted,PartAttached,PartDropped}
public class GameEvents {
 public static GameEvents onEditorPartEvent=new GameEvents();
 public Action<ConstructionEventType,Part> fire;
 public void Add(Action<ConstructionEventType,Part> a){if(a.Target==null)throw new Exception("KSP requires an instance callback");fire=a;}
 public void Remove(Action<ConstructionEventType,Part> a){}
}
public enum SymmetryMethod{Radial,Mirror}
public enum AttachModes{STACK,SRF_ATTACH}
public class AttachNode {public string id;public Part attachedPart;}
public class Transform {
 public Quaternion rotation=new Quaternion(Q.Identity);public Vector3 position;
 public Vector3 right{get{return rotation*new Vector3(V.UnitX);}}
 public Vector3 up{get{return rotation*Vector3.up;}}
 public Vector3 forward{get{return rotation*Vector3.forward;}}
}
public static class HighLogic {public static bool LoadedSceneIsEditor=true;}
public class ConfigNode:Dictionary<string,string>{
 public ConfigNode(string type){}
 public void AddValue(string key,object value){Add(key,value.ToString());}
}
public class PartResourceDefinition {public string name;public bool isVisible=true,isTweakable=false;}
public class PartResource {public double capacity,amount;}
public class ResourceList:Dictionary<string,PartResource>{public bool Contains(string key){return ContainsKey(key);}}
public class Part {
 public ResourceList Resources=new ResourceList(),SimulationResources=new ResourceList();
 public int misses,changes;
 public void Flow(string name){if(!SimulationResources.Contains(name))misses++;}
 public PartResource AddResource(ConfigNode node){
  var key=node["name"];
  if(node["flowState"]!="True"||node["hideFlow"]!="False"||node["isVisible"]!="True"||node["isTweakable"]!="False")throw new Exception("resource flags");
  var r=new PartResource{amount=double.Parse(node["amount"]),capacity=double.Parse(node["maxAmount"])};
  SimulationResources[key]=new PartResource{amount=r.amount,capacity=r.capacity};
  Flow(key);Resources.Add(key,r);changes++;return r;
 }
 public Part partInfo,potentialParent,originalPart;
 public string name;
 public Part(string id){name=id;partInfo=this;}
 public List<Part> children=new List<Part>(),symmetryCounterparts=new List<Part>();
 public Quaternion initRotation=new Quaternion(Q.Identity),attRotation0=new Quaternion(Q.Identity),attRotation=new Quaternion(Q.Identity);public Transform transform=new Transform();
 public SymmetryMethod symMethod;
 public AttachNode top=new AttachNode{id="top"},bottom=new AttachNode{id="bottom"};
 public AttachNode FindAttachNode(string s){return s=="top"?top:bottom;}
 public void SetSymmetryValues(Vector3 v,Quaternion r){transform.position=v;transform.rotation=r;}
 public void OnWillBeCopied(bool a){} public void OnWasCopied(Part p,bool a){} public void OnCopy(Part p,bool a){}
}
class Attachment {
 public Part potentialParent;public AttachNode callerPartNode,otherPartNode;
 public Quaternion rotation=new Quaternion(Q.Identity);public bool possible=true;public AttachModes mode=AttachModes.STACK;
}
public class EditorLogic {
 public static Part SelectedPart,RootPart;
 public static Quaternion VesselRotation=new Quaternion(Q.Identity);
 public SymmetryMethod symmetryMethod=SymmetryMethod.Radial;
 Attachment current;int stock;
 [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
 Attachment checkAttach(Part p){return current;}
 [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
 void createSymmetry(int mode,Attachment a){stock++;}
 [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
 void UpdateSymmetry(Part p,int i,Part h,AttachNode n){stock++;}
 void deleteSymmetryParts(){SelectedPart.symmetryCounterparts.Clear();}
 Part DuplicatePart(Part p){return new Part(p.name);}
 void UpdatePartAndChildren(Part p,Part copy,SymmetryMethod method){}
 void Test(){
  var hub=RootPart=new Part("RWG.Hub.375");
  var p=SelectedPart=new Part("RWR.SquareRound.375");
  p.potentialParent=hub;
  current=new Attachment{potentialParent=hub,callerPartNode=p.top,otherPartNode=hub.top};
  GameEvents.onEditorPartEvent.fire(ConstructionEventType.PartCreated,p);
  if(Math.Abs(checkAttach(p).rotation.q.Y+.38268346f)>.0001)throw new Exception("angle");
  current.rotation=new Quaternion(Q.Identity);
  hub.transform.rotation=Quaternion.AngleAxis(-45,Vector3.up);
  if(checkAttach(p).rotation.q.Y!=0)throw new Exception("duplicate rotation");
  hub.transform.rotation=new Quaternion(Q.Identity);
  foreach(string id in new[]{"RWR.SquareRound.375","RWSD.Docking.125","RWR.Square500.XL"}){
   p.name=id;
   GameEvents.onEditorPartEvent.fire(ConstructionEventType.PartCreated,p);
   foreach(Vector3 axis in new[]{Vector3.forward,new Vector3(V.UnitX)})
    foreach(int tilt in new[]{0,90,-90,180}){
     p.attRotation=Quaternion.AngleAxis(tilt,axis);
     current.rotation=new Quaternion(Q.Identity);
     Quaternion q=checkAttach(p).rotation*p.attRotation;
     Vector3 face=q*new Vector3(V.Normalize(V.UnitX+V.UnitZ));
     if(Math.Max(Math.Abs(face.v.X),Math.Max(Math.Abs(face.v.Y),Math.Abs(face.v.Z)))<.9999)throw new Exception("face "+id+tilt);
    }
  }
  p.attRotation=new Quaternion(Q.Identity);
  hub.name="RWR.SquareHub.375";
  current.rotation=new Quaternion(Q.Identity);
  if(Math.Abs(checkAttach(p).rotation.q.Y+.38268346f)>.0001)throw new Exception("square hub interface");
  current.rotation=new Quaternion(Q.Identity);
  hub.name="RWG.Hub.375";
  p.transform.position=new Vector3(new V(0,3,0));
  current.otherPartNode=new AttachNode{id="left"};createSymmetry(3,current);
  current.otherPartNode=hub.top;hub.bottom.attachedPart=new Part("occupied");createSymmetry(1,current);
  hub.bottom.attachedPart=null;
  if(stock!=2)throw new Exception("stock fallback");
  for(int i=0;i<2;i++)createSymmetry(1,current);
  if(stock!=2 || p.symmetryCounterparts.Count!=1)throw new Exception("pair");
  Part b=p.symmetryCounterparts[0];
  if(Math.Abs(b.transform.position.v.Y+3)>.0001 || b.transform.up.v.Y>-.999)throw new Exception("opposite");
  hub.top.attachedPart=p;hub.bottom.attachedPart=b;
  UpdateSymmetry(p,1,hub,p.top);
  if(stock!=2)throw new Exception("update");
  GameEvents.onEditorPartEvent.fire(ConstructionEventType.PartAttached,p);
  if(checkAttach(p).rotation.q.Y!=0)throw new Exception("existing");
  foreach(string id in new[]{"RWR.Square375.XL","RWR.SquareRound.250","RWSD.Docking.125","RWR.SquareHub.500"})
  foreach(float tilt in new[]{0f,90f,-90f,180f})
  foreach(float roll in new[]{-45f,45f,135f,17f}){
   VesselRotation=Quaternion.AngleAxis(90,Vector3.forward);
   Quaternion visible=VesselRotation*Quaternion.AngleAxis(tilt,Vector3.forward)*Quaternion.AngleAxis(roll,Vector3.up);
   for(int repeat=0;repeat<3;repeat++){
    var copy=SelectedPart=new Part(id);
    if(repeat==1)copy.children.Add(new Part("RWSD.Docking.125"));
    copy.originalPart=new Part(id);
    copy.originalPart.transform.rotation=visible;
    // The clone may have already lost the source roll before PartCopied.
    copy.transform.rotation=repeat==0?visible:VesselRotation;
    copy.initRotation=repeat==2?Quaternion.AngleAxis(90,Vector3.up):new Quaternion(Q.Identity);
    GameEvents.onEditorPartEvent.fire(ConstructionEventType.PartCopied,copy);
    if(Math.Abs(Q.Dot(copy.transform.rotation.q,visible.q))<.99999f)throw new Exception("wrong pickup pose");
    var held=VesselRotation*copy.initRotation*copy.attRotation;
    if(Math.Abs(Q.Dot(held.q,visible.q))<.99999f)throw new Exception("skewed while held");
    current.rotation=VesselRotation*copy.initRotation;
    var result=checkAttach(copy).rotation*copy.attRotation;
    if(Math.Abs(Q.Dot(result.q,visible.q))<.99999f)throw new Exception("skewed copy "+id+tilt+" "+roll);
    GameEvents.onEditorPartEvent.fire(ConstructionEventType.PartAttached,copy);
    copy.originalPart=new Part(id);
    copy.attRotation=Quaternion.AngleAxis(31,Vector3.up);
    GameEvents.onEditorPartEvent.fire(ConstructionEventType.PartPicked,copy);
    held=VesselRotation*copy.initRotation*copy.attRotation;
    if(Math.Abs(Q.Dot(held.q,visible.q))<.99999f)throw new Exception("skewed on re-pickup");
   }
  }
  // Replay a pickup where the stock snap basis changes 45 degrees after free drag.
  VesselRotation=new Quaternion(Q.Identity);
  foreach(string parentId in new[]{"RWR.SquareHub.250","RWG.Hub.250","RWR.Square250.XL"})
  foreach(string childId in new[]{"RWR.Square250.Medium","RWSD.Docking.125","RWR.SquareRound.250","RWR.SquareReducer.125.250","RWR.SquareReducer.250.375"})
  foreach(int tilt in new[]{0,90,-90,180})
  foreach(int drift in new[]{45,-45})
  foreach(var action in new[]{ConstructionEventType.PartPicked,ConstructionEventType.PartCopied}){
   var mount=RootPart=new Part(parentId);

   var section=SelectedPart=new Part(childId);
   var expected=Quaternion.AngleAxis(tilt,Vector3.forward)*Quaternion.AngleAxis(-45,Vector3.up);
   if(parentId=="RWR.Square250.XL")mount.transform.rotation=expected;
   section.transform.rotation=expected;
   section.children.Add(new Part("stock"));
   for(int pass=0;pass<3;pass++){
    GameEvents.onEditorPartEvent.fire(action,section);
    var axis=expected*Vector3.up;
    current=new Attachment{potentialParent=mount,callerPartNode=section.bottom,otherPartNode=mount.top};
    current.rotation=Quaternion.AngleAxis(drift,axis);
    section.transform.rotation=checkAttach(section).rotation*section.attRotation;
    if(Math.Abs(Q.Dot(section.transform.rotation.q,expected.q))<.99999f)throw new Exception("roll lost on resnap "+action+" "+parentId+" "+tilt);
    GameEvents.onEditorPartEvent.fire(ConstructionEventType.PartAttached,section);
   }
  }
  Console.WriteLine("PASS 720 repeated stack snaps with changed drag basis");
  var unrelated=new Part("stock");
  GameEvents.onEditorPartEvent.fire(ConstructionEventType.PartCopied,unrelated);
  if(unrelated.attRotation.q.W!=1)throw new Exception("unrelated part changed");
  Console.WriteLine("PASS 192 copy and 192 re-pickup, drag and placement checks, including branches and manual roll");
  Console.WriteLine("PASS alignment, already aligned, side and occupied fallback, opposing pair, repeat preview, attached update, existing part");
 }
 static void Main(){
  typeof(RWStationEditor).GetMethod("Start",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).Invoke(new RWStationEditor(),null);
  new EditorLogic().Test();
  StorageTest.Run();
 }
}



class StorageTest {
 [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
 static PartResource AddResource(Part p,PartResourceDefinition d,float capacity,float amount){
  p.Flow(d.name);
  return null;
 }
 public static void Run(){
  var def=new PartResourceDefinition{name="ElectricCharge"};
  var control=new Part("RWR.Square250.XL");
  AddResource(control,def,60,30);
  if(control.misses!=1)throw new Exception("baseline failed");
  RWStationEditor.InstallStorage(new HarmonyLib.Harmony("RWSS.ResourceTests"),typeof(StorageTest));
  foreach(string id in new[]{"RW.LAB.375","ID.FoldTank.125","RWSD.Docking.125","RWR.SquareReducer.125.250","RWR.Docking.500","stock"}){
   var other=new Part(id);
   if(AddResource(other,def,60,30)!=null||other.misses!=1)throw new Exception("unrelated "+id);
  }
  HighLogic.LoadedSceneIsEditor=false;
  if(AddResource(control,def,60,30)!=null||control.misses!=2)throw new Exception("flight");
  HighLogic.LoadedSceneIsEditor=true;
  int count=0;
  foreach(var file in System.IO.Directory.GetFiles("GameData/RoosterWorksStationSupport/Parts","*.cfg")){
   var cfg=System.IO.File.ReadAllText(file);
   var id=System.IO.Path.GetFileNameWithoutExtension(file).Replace('_','.');
   var p=new Part(id);
   if(!cfg.Contains("moduleID = SupportStorage")&&!cfg.Contains("moduleID = HubStorage")){
    if(AddResource(p,def,60,30)!=null)throw new Exception("unexpected "+id);
    continue;
   }
   count++;
   foreach(var name in "ElectricCharge MonoPropellant LiquidFuel Oxidizer XenonGas CarbonDioxide Ammonia Hydrogen Nitrogen Oxygen Food Water EnrichedUranium DepletedFuel".Split(' ')){
    def.name=name;
    foreach(float amount in new[]{0f,12.345f,60f}){
     var result=AddResource(p,def,60,amount);
     if(result==null||p.Resources[name]!=result||result.capacity!=60||result.amount!=amount||p.SimulationResources[name].amount!=amount||p.misses!=0)throw new Exception("storage "+id);
     p.Resources.Remove(name);
    }
   }
   if(p.changes!=42)throw new Exception("change count");
  }
  if(count!=34)throw new Exception("part count "+count);
  Console.WriteLine("PASS 1428 resource registrations, existing simulation copies, flight and non-storage fallbacks");
 }
}
