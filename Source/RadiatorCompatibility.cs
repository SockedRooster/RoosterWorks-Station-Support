using System;
using System.Collections.Generic;

// Mirror the type lookup used by Part.AddModule. The older standalone bridge
// implements cooling itself, while the Kerbalism wrapper delegates to a native radiator.
public static class RWSSRadiatorCompatibility
{
    public static IEnumerable<string> ModuleManagerAddToModList()
    {
        Type wrapper = AssemblyLoader.GetClassByName(typeof(PartModule), "SystemHeatRadiatorKerbalism");
        Type native = AssemblyLoader.GetClassByName(typeof(PartModule), "ModuleSystemHeatRadiator");
        if (wrapper != null && native != null && wrapper.FullName == "KERBALISM.SystemHeatRadiatorKerbalism"
            && !native.IsAssignableFrom(wrapper))
            yield return "RWSSKerbalismRadiatorCompanion";
    }
}

// SystemHeat's editor PAW leaves RadiatorStatus at its flight default.
// The fin bank's System Flux already shows the planner's actual heat rejection.
public class RWSSIntegralRadiatorReadout : PartModule
{
    public override void OnStart(StartState state)
    {
        base.OnStart(state);
        if (!HighLogic.LoadedSceneIsEditor) return;
        foreach (PartModule module in part.Modules)
        {
            if (module.moduleName != "ModuleSystemHeatRadiator") continue;
            foreach (string name in new[] { "RadiatorStatus", "RadiatorEfficiency", "status" })
            {
                BaseField field = module.Fields[name];
                if (field != null) field.guiActiveEditor = false;
            }
        }
    }
}
