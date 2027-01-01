using UnityEngine;

// Stock ModuleLight owns the on/off switch, action group and EC consumption.
// The approach light is available while the port's docking face is free.
public class ModuleRWApproachBlink : PartModule
{
    [KSPField(isPersistant=true, guiActive=true, guiActiveEditor=true, guiName="Approach blink")]
    [UI_Toggle(enabledText="On", disabledText="Off")]
    public bool flashing;
    [KSPField(isPersistant=true, guiActive=true, guiActiveEditor=true, guiName="Flash period", guiUnits=" s", guiFormat="F1")]
    [UI_FloatRange(minValue=0.4f,maxValue=4f,stepIncrement=0.2f)]
    public float period=1.2f;
    private ModuleLight stock;
    private ModuleDockingNode port;
    private AttachNode face;
    private bool locked;
    private readonly string[] eventNames = { "ToggleLights", "LightsOn", "LightsOff" };
    private readonly string[] actionNames = { "ToggleLightAction", "LightOnAction" };
    private readonly bool[] eventStates = new bool[3], actionStates = new bool[2];
    private Light lamp;
    private Renderer lens;
    private bool masked;
    private int mask;
    private float clock;
    private MaterialPropertyBlock original, dark;
    public override void OnStart(StartState state)
    {
        base.OnStart(state);
        stock=part.FindModuleImplementing<ModuleLight>();
        if(stock!=null)
        {
            stock.Fields["castLight"].guiActive=false;
            stock.Fields["castLight"].guiActiveEditor=false;
        }
        port=part.FindModuleImplementing<ModuleDockingNode>();
        if(port!=null) face=part.FindAttachNode(port.referenceAttachNode);
        Transform beam=part.FindModelTransform("RW_DockingApproachLight");
        Transform glass=part.FindModelTransform("RW_DockingDiffuser");
        if(beam!=null) lamp=beam.GetComponent<Light>();
        if(glass!=null) lens=glass.GetComponent<Renderer>();
        if(stock!=null && stock.isBlinking){stock.isBlinking=false;flashing=true;}
        original=new MaterialPropertyBlock();dark=new MaterialPropertyBlock();
        UpdateInterlock();
    }
    private void UpdateInterlock()
    {
        if(stock==null || port==null)return;
        bool occupied=ModuleRWServicePassage.FaceOccupied(port,face);
        if(occupied && stock.isOn)
        {
            Restore();
            stock.SetLightState(false,false);
            if(locked)stock.Events["LightsOn"].active=false;
        }
        if(occupied==locked)return;
        locked=occupied;
        for(int i=0;i<eventNames.Length;i++)
        {
            BaseEvent control=stock.Events[eventNames[i]];
            if(locked)eventStates[i]=control.active;
            control.active=!locked && eventStates[i];
        }
        for(int i=0;i<actionNames.Length;i++)
        {
            BaseAction control=stock.Actions[actionNames[i]];
            if(locked)actionStates[i]=control.active;
            control.active=!locked && actionStates[i];
        }
        Fields["flashing"].guiActive=Fields["flashing"].guiActiveEditor=!locked;
        Fields["period"].guiActive=Fields["period"].guiActiveEditor=!locked;
    }
    void LateUpdate()
    {
        UpdateInterlock();
        if(stock==null || !stock.isOn || !flashing || lamp==null || lens==null)
        { Restore();clock=0;return; }
        float cycle=Mathf.Max(.4f,period);
        clock=(clock+Time.deltaTime)%cycle;
        if(clock<cycle*.5f){Restore();return;}
        if(masked)return;
        mask=lamp.cullingMask;lens.GetPropertyBlock(original);lens.GetPropertyBlock(dark);
        dark.SetColor("_EmissiveColor",Color.black);
        lamp.cullingMask=0;lens.SetPropertyBlock(dark);masked=true;
    }
    void Restore()
    {
        if(!masked)return;
        if(lamp!=null)lamp.cullingMask=mask;
        if(lens!=null)lens.SetPropertyBlock(original);
        masked=false;
    }
    void OnDisable(){Restore();}
}
