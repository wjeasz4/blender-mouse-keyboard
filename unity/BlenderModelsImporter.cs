// Optional. Copy into any "Editor" folder of a Unity project.
// Sets up every FBX placed inside a folder called "BlenderModels"; everything else is left alone.
//  - characters become Humanoid, other rigs Generic
//  - clips get clean names, loops loop, and root motion is baked so planted feet stay planted
//  - hair, beards and lashes (materials ending in _hair) become cut-out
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
        if (n.EndsWith("_hair_color"))
        {
            t.alphaIsTransparency = true;
            t.mipMapsPreserveCoverage = true;   // otherwise thin hair disappears with distance
            t.alphaTestReferenceValue = .4f;
        }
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
        // Humanoid clips drop every bone that is not part of a human body. Keep the cape moving.
        AvatarMask all = null;
        var paths = m.transformPaths;
        if (paths.Any(p => p.EndsWith("/cape1")))
        {
            all = new AvatarMask { transformCount = paths.Length };
            for (int i = 0; i < paths.Length; i++)
            {
                all.SetTransformPath(i, paths[i]);
                all.SetTransformActive(i, paths[i].Contains("/cape"));
            }
        }
        foreach (var c in clips)
        {
            if (all)
            {
                c.maskType = ClipAnimationMaskType.CreateFromThisModel;
                c.ConfigureClipFromMask(all);
            }
            c.name = c.takeName.Substring(c.takeName.LastIndexOf('|') + 1);
            c.loopTime = info.Contains(c.name + " loop");
            c.lockRootRotation = c.lockRootHeightY = c.lockRootPositionXZ = true;
            c.keepOriginalOrientation = c.keepOriginalPositionY = c.keepOriginalPositionXZ = true;
        }
        m.clipAnimations = clips.Where(c => c.name != "0_Rest").ToArray();
    }

    // <material>_mask.png for characters with several texture sets, else <model>_mask.png.
    Texture2D Mask(string material)
    {
        foreach (string n in new[] { material, Path.GetFileNameWithoutExtension(assetPath) })
        {
            string file = Path.Combine(Path.GetDirectoryName(assetPath), n + "_mask.png").Replace('\\', '/');
            if (!File.Exists(file)) continue;
            context.DependsOnArtifact(file);
            return AssetDatabase.LoadAssetAtPath<Texture2D>(file);
        }
        return null;
    }

    static void CutOut(Material m)
    {
        if (m.HasProperty("_Mode")) m.SetFloat("_Mode", 1);            // Built-in
        if (m.HasProperty("_AlphaClip")) m.SetFloat("_AlphaClip", 1);  // URP
        if (m.HasProperty("_Cull")) m.SetFloat("_Cull", 0);
        if (m.HasProperty("_Surface")) m.SetFloat("_Surface", 0);
        foreach (string s in new[] { "_SrcBlend", "_ZWrite" }) if (m.HasProperty(s)) m.SetFloat(s, 1);
        if (m.HasProperty("_DstBlend")) m.SetFloat("_DstBlend", 0);
        m.SetFloat("_Cutoff", .4f);
        m.SetOverrideTag("RenderType", "TransparentCutout");
        m.DisableKeyword("_ALPHABLEND_ON"); m.DisableKeyword("_ALPHAPREMULTIPLY_ON"); m.DisableKeyword("_SURFACE_TYPE_TRANSPARENT");
        m.EnableKeyword("_ALPHATEST_ON");
        m.renderQueue = 2450;
    }

    // FBX cannot reference a metallic/smoothness map, so link the mask here.
    void OnPostprocessModel(GameObject root)
    {
        if (!Mine) return;
        foreach (var mat in root.GetComponentsInChildren<Renderer>().SelectMany(r => r.sharedMaterials).Distinct())
        {
            if (!mat) continue;
            bool hair = mat.name.EndsWith("_hair");
            if (hair) CutOut(mat);
            if (!hair && !mat.name.EndsWith("_baked") || !mat.HasProperty("_MetallicGlossMap")) continue;
            var mask = Mask(mat.name.Substring(0, mat.name.LastIndexOf('_')));
            if (!mask) continue;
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
