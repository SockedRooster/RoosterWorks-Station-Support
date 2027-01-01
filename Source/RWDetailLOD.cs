using System.Collections.Generic;
using UnityEngine;

// Central flight-only visibility pass. Never change B9 activation or colliders.
[KSPAddon(KSPAddon.Startup.Flight, false)]
public sealed class RWDetailLOD : MonoBehaviour
{
    sealed class Detail
    {
        internal readonly List<MeshRenderer> meshes = new List<MeshRenderer>();
        internal float width, radius;
        internal bool hidden;
        internal int seen;
        internal Detail(Part part)
        {
            Transform root = part.transform.Find("model");
            if (root == null) return;
            AttachNode top = part.FindAttachNode("top");
            width = top == null ? 5f : Mathf.Clamp(top.size,1,4)*1.25f;
            radius = width + (top == null ? 0f : top.position.magnitude);
            foreach (var mesh in root.GetComponentsInChildren<MeshRenderer>(true))
            {
                string n = mesh.name;
                if (!mesh.forceRenderingOff && (n.StartsWith("RW_Hardware_", System.StringComparison.Ordinal)
                    || n.StartsWith("RW_Inline_", System.StringComparison.Ordinal)
                    || n.StartsWith("RW_Saddle_", System.StringComparison.Ordinal)))
                    meshes.Add(mesh);
            }
        }
        internal void Hide(bool value)
        {
            if (hidden == value) return;
            hidden = value;
            foreach (var mesh in meshes) if (mesh != null) mesh.forceRenderingOff = value;
        }
    }

    readonly Dictionary<Part,Detail> parts = new Dictionary<Part,Detail>();
    readonly List<Part> stale = new List<Part>();
    float nextScan, nextCheck;
    int pass;

    void Scan()
    {
        ++pass;
        foreach (var vessel in FlightGlobals.VesselsLoaded)
        {
            if (vessel == null || vessel.parts == null) continue;
            foreach (Part p in vessel.parts)
            {
                if (p == null || p.partInfo == null || p.partInfo.manufacturer != "RoosterWorks") continue;
                Detail d;
                if (!parts.TryGetValue(p,out d)) parts.Add(p,d=new Detail(p));
                d.seen = pass;
            }
        }
        foreach (var pair in parts)
            if (pair.Value.seen != pass) { pair.Value.Hide(false); stale.Add(pair.Key); }
        foreach (Part p in stale) parts.Remove(p);
        stale.Clear();
    }

    internal static bool Distant(float distanceSquared,float radius,float width,float focal,bool hidden)
    {
        float limit = radius + width*focal/(hidden ? 105f : 85f);
        return distanceSquared > limit*limit;
    }

    void LateUpdate()
    {
        float now = Time.unscaledTime;
        if (now < nextCheck) return;
        nextCheck = now + .15f;
        if (!FlightGlobals.ready || FlightCamera.fetch == null || MapView.MapIsEnabled ||
            CameraManager.Instance == null || CameraManager.Instance.currentCameraMode != CameraManager.CameraMode.Flight)
        { Restore(); return; }
        Camera camera = FlightCamera.fetch.mainCamera;
        if (camera == null || camera.orthographic || camera.pixelHeight <= 0) { Restore(); return; }
        if (now >= nextScan) { nextScan = now + 1f; Scan(); }
        float focal = .5f*camera.pixelHeight/Mathf.Tan(.5f*camera.fieldOfView*Mathf.Deg2Rad);
        Vector3 eye = camera.transform.position;
        foreach (var pair in parts)
        {
            Detail d = pair.Value;
            if (d.meshes.Count == 0 || pair.Key == null) continue;
            d.Hide(Distant((pair.Key.transform.position-eye).sqrMagnitude,d.radius,d.width,focal,d.hidden));
        }
    }
    void Restore() { foreach (var d in parts.Values) d.Hide(false); }
    void OnDisable() { Restore(); parts.Clear(); nextScan = 0; }
}
