$ErrorActionPreference='Stop'
$src=Get-Content "$PSScriptRoot/../RWDetailLOD.cs" -Raw
$method=$src.Substring($src.IndexOf('internal static bool Distant'),$src.IndexOf('void LateUpdate')-$src.IndexOf('internal static bool Distant'))
@"
class Test {
$method
static void Main(){
 for(int size=1;size<=4;size++){
  float w=size*1.25f;
  foreach(float focal in new float[]{500,1000,2000}){
   bool off=false;
   foreach(int px in new int[]{180,90,80,86,95,104,110,101,87}){
    float d=w+w*focal/px;
    off=Distant(d*d,w,w,focal,off);
    if(off!=(px==80||px==86||px==95||px==104))throw new System.Exception("Unexpected transition");
   }
  }
 }
 System.Console.WriteLine("PASS 108 distance transitions including hysteresis and zoom");
}
}
"@ | Set-Content "$env:TEMP\RWDetailTest.cs"
& "$env:windir/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo "/out:$env:TEMP\RWDetailTest.exe" "$env:TEMP\RWDetailTest.cs"
if($LASTEXITCODE){throw 'compile failed'}
& "$env:TEMP\RWDetailTest.exe"
if($LASTEXITCODE){throw 'test failed'}
