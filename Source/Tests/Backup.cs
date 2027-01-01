using System;
using System.Collections.Generic;
namespace UnityEngine { public static class Time { public static int frameCount; public static float fixedTime; } }
namespace CommNet {
 [Flags] public enum VesselControlState {None=0,ProbeNone=2,Partial=8,ProbePartial=10,Full=16,ProbeFull=18}
 public interface ICommNetControlSource {VesselControlState GetControlSourceState();}
}
public class KSPField:Attribute {public bool guiActive,isPersistant; public string guiName;}
public class HighLogic {public static bool LoadedSceneIsFlight=true;}
public class PartModule {public bool moduleIsEnabled=true,isEnabled=true,enabled=true;}
public class Vessel {public List<Part> parts=new List<Part>();}
public class Part {
 public uint flightID;
 public List<PartModule> Modules=new List<PartModule>();
 public T FindModuleImplementing<T>() where T:class {return Modules.Find(m=>m is T) as T;}
 public AttachNode FindAttachNode(string id){return null;}
 public int GetInstanceID(){return GetHashCode();}
}
public class ModuleDockingNode:PartModule { public string referenceAttachNode; public bool docked=true;}
public class AttachNode {}
public class ModuleSAS:PartModule {}
public class ModuleReactionWheel:PartModule {}
public class ModuleRWServicePassage {public static bool FaceOccupied(ModuleDockingNode n,AttachNode f){return n.docked;}}
public class ModuleCommand:PartModule,CommNet.ICommNetControlSource {
 public enum StartState {Flight}
 public enum ModuleControlState {NoControlPoint}
 public bool commCapable,IsHibernating;
 public string controlSrcStatusText;
 public ModuleControlState moduleState;
 public CommNet.VesselControlState localVesselControlState,stock=CommNet.VesselControlState.ProbeFull;
 public Part part=new Part();
 public Vessel vessel;
 public virtual void OnStart(StartState s){}
 public virtual CommNet.VesselControlState UpdateControlSourceState(){return localVesselControlState=stock;}
 public int reads;
 public CommNet.VesselControlState GetControlSourceState(){reads++;return localVesselControlState;}
}
class BackupTest {
 static Vessel v=new Vessel();
 static ModuleRWPortCommand Make(uint id){
  var m=new ModuleRWPortCommand{vessel=v};
  m.part.flightID=id;v.parts.Add(m.part);
  m.part.Modules.AddRange(new PartModule[]{m,new ModuleDockingNode(),new ModuleReactionWheel(),new ModuleSAS()});
  m.OnStart(ModuleCommand.StartState.Flight);return m;
 }
 static void Main(){
  var a=Make(7);var b=Make(1);var c=Make(4);
  Action<string> check=expected=>{
   for(int i=0;i<2;i++){UnityEngine.Time.fixedTime+=.02f; foreach(var p in v.parts) p.FindModuleImplementing<ModuleCommand>().UpdateControlSourceState();}
   var actual=a.portMode+b.portMode+c.portMode;
   if(actual!=expected)throw new Exception(actual+" expected "+expected);
   foreach(var m in new[]{a,b,c})
    if(m.part.FindModuleImplementing<ModuleSAS>().moduleIsEnabled!=(m.portMode!="Standby"))throw new Exception("SAS");
  };
  check("StandbyBackupStandby");v.parts.Reverse();check("StandbyBackupStandby");
  b.IsHibernating=true;check("StandbyStandbyBackup");b.IsHibernating=false;
  var cmd=new ModuleCommand();cmd.part.Modules.Add(cmd);v.parts.Add(cmd.part);
  check("StandbyStandbyStandby");
  cmd.stock=CommNet.VesselControlState.ProbePartial;check("StandbyStandbyStandby");
  cmd.stock=CommNet.VesselControlState.ProbeNone;check("StandbyBackupStandby");
  b.stock=CommNet.VesselControlState.None;check("StandbyBackupStandby");
  if(b.GetControlSourceState()!=CommNet.VesselControlState.None)throw new Exception("Stock limits bypassed");
  a.part.FindModuleImplementing<ModuleDockingNode>().docked=false;check("FreeStandbyStandby");
  a.stock=CommNet.VesselControlState.None;check("FreeBackupStandby");
  v.parts.Remove(a.part); b.stock=CommNet.VesselControlState.ProbeFull;check("FreeBackupStandby");
  v=new Vessel();
  var ports=new List<ModuleRWPortCommand>();
  for(uint n=1;n<=64;n++) ports.Add(Make(n));
  cmd.reads=0;v.parts.Add(cmd.part);
  for(int t=0;t<100;t++){
   UnityEngine.Time.fixedTime+=.02f;
   foreach(var m in ports)m.UpdateControlSourceState();
   if(ports.FindAll(m=>m.portMode=="Backup").Count!=1)throw new Exception("backup count");
  }
  if(cmd.reads!=100)throw new Exception("reads "+cmd.reads);
  var primary=new ModuleCommand();primary.part.Modules.Add(primary);primary.UpdateControlSourceState();
  v.parts.Add(primary.part);ports[0].UpdateControlSourceState();
  if(ports[0].portMode!="Standby")throw new Exception("same step join");
  v.parts.Remove(primary.part);ports[0].UpdateControlSourceState();
  if(ports[0].portMode!="Backup")throw new Exception("same step split");
  Console.WriteLine("64 occupied ports x 100 steps: 100 scans. Same-step join and split passed.");
  Console.WriteLine("Backup election, order, hibernation, external control, power and split scenarios passed");
 }
}

