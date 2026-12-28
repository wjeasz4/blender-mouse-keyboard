// Optional. Copy into any "Editor" folder of a Unity project.
// Sets up every FBX placed inside a folder called "BlenderModels"; everything else is left alone.
//  - characters become Humanoid, other rigs Generic
//  - clips get clean names, loops loop, and root motion is baked so planted feet stay planted
//  - palette textures stay crisp, normal maps are marked as normal maps
#if UNITY_EDITOR
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

public class BlenderModelsImporter : AssetPostprocessor
{
    bool Mine => assetPath.Replace('\\', '/').Contains("/BlenderModels/");

    void OnPreprocessTexture()
    {
        if (!Mine) return;
        var t = (TextureImporter)assetImporter;
        string n = Path.GetFileNameWithoutExtension(assetPath).ToLowerInvariant();
        if (n.EndsWith("_palette"))
        {
            t.filterMode = FilterMode.Point;
            t.mipmapEnabled = false;
            t.textureCompression = TextureImporterCompression.Uncompressed;
        }
        if (n.EndsWith("_normal")) t.textureType = TextureImporterType.NormalMap;
        if (n.EndsWith("_mask")) t.sRGBTexture = false;
    }

    // <name>_clips.txt is written by the exporter: "humanoid" or "generic", then one "Clip loop|once" per line.
    string[] Info()
    {
        string p = Path.Combine(Path.GetDirectoryName(assetPath), Path.GetFileNameWithoutExtension(assetPath) + "_clips.txt");
        return File.Exists(p) ? File.ReadAllLines(p).Select(l => l.Trim()).ToArray() : new string[0];
    }

    void OnPreprocessModel()
    {
        if (!Mine) return;
        var m = (ModelImporter)assetImporter;
        m.importCameras = m.importLights = false;
        var info = Info();
        if (info.Length == 0) { m.importAnimation = false; m.animationType = ModelImporterAnimationType.None; return; }
        m.animationType = info[0] == "humanoid" ? ModelImporterAnimationType.Human : ModelImporterAnimationType.Generic;
        m.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
    }

    void OnPreprocessAnimation()
    {
        if (!Mine) return;
        var m = (ModelImporter)assetImporter;
        var info = Info();
        var clips = m.defaultClipAnimations;
        foreach (var c in clips)
        {
            c.name = c.takeName.Substring(c.takeName.LastIndexOf('|') + 1);
            c.loopTime = info.Contains(c.name + " loop");
            c.lockRootRotation = c.lockRootHeightY = c.lockRootPositionXZ = true;
            c.keepOriginalOrientation = c.keepOriginalPositionY = c.keepOriginalPositionXZ = true;
        }
        m.clipAnimations = clips.Where(c => c.name != "0_Rest").ToArray();
    }

    // FBX cannot reference a metallic/smoothness map, so link <name>_mask.png here.
    void OnPostprocessModel(GameObject root)
    {
        if (!Mine) return;
        string file = Path.Combine(Path.GetDirectoryName(assetPath), Path.GetFileNameWithoutExtension(assetPath) + "_mask.png").Replace('\\', '/');
        if (!File.Exists(file)) return;
        context.DependsOnArtifact(file);
        var mask = AssetDatabase.LoadAssetAtPath<Texture2D>(file);
        if (!mask) return;
        foreach (var mat in root.GetComponentsInChildren<Renderer>().SelectMany(r => r.sharedMaterials).Distinct())
        {
            if (!mat || !mat.name.EndsWith("_baked") || !mat.HasProperty("_MetallicGlossMap")) continue;
            mat.SetTexture("_MetallicGlossMap", mask);
            mat.EnableKeyword("_METALLICGLOSSMAP");       // Built-in
            mat.EnableKeyword("_METALLICSPECGLOSSMAP");   // URP
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", 1);
            if (mat.HasProperty("_GlossMapScale")) mat.SetFloat("_GlossMapScale", 1);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", 1);
        }
    }
}
#endif
