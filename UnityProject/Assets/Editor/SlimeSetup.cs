using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEditor.U2D.Sprites;
using UnityEngine;

/// <summary>
/// Turns the strips in Assets/Art/Slime into sliced sprites, animation clips, an Animator
/// controller, a prefab and a playable demo scene. Driven entirely by slime_strips.json,
/// so re-exporting the art and re-running the menu item is the whole update process.
/// </summary>
public static class SlimeSetup
{
    const string Art = "Assets/Art/Slime";
    const string Generated = "Assets/Generated";
    const string ScenePath = "Assets/Scenes/SlimeDemo.unity";
    const string PrefabPath = "Assets/Prefabs/Slime.prefab";

    [Serializable] class Anim { public string name; public string file; public int frames; public float fps; public bool loop; }
    [Serializable] class Meta { public int cellWidth; public int cellHeight; public float pixelsPerUnit; public float pivotX; public float pivotY; public Anim[] animations; }

    [MenuItem("Slime/Rebuild Assets and Demo Scene")]
    public static void Rebuild()
    {
        var meta = JsonUtility.FromJson<Meta>(File.ReadAllText(Art + "/slime_strips.json"));
        foreach (var dir in new[] { Generated, "Assets/Scenes", "Assets/Prefabs" }) Directory.CreateDirectory(dir);
        AssetDatabase.Refresh();

        var controller = AnimatorController.CreateAnimatorControllerAtPath(Generated + "/Slime.controller");
        var machine = controller.layers[0].stateMachine;
        Sprite first = null;

        foreach (var a in meta.animations)
        {
            var sprites = Slice(Art + "/" + a.file, a, meta);
            if (first == null) first = sprites[0];
            var state = machine.AddState(a.name);
            state.motion = Clip(a, sprites);
            if (a.name == "idle") machine.defaultState = state;
        }

        var prefab = BuildPrefab(controller, first);
        BuildScene(prefab);
        AssetDatabase.SaveAssets();
        Debug.Log("[SlimeSetup] done");
    }

    static Sprite[] Slice(string path, Anim a, Meta meta)
    {
        var importer = (TextureImporter)AssetImporter.GetAtPath(path);
        importer.textureType = TextureImporterType.Sprite;
        importer.spriteImportMode = SpriteImportMode.Multiple;
        importer.spritePixelsPerUnit = meta.pixelsPerUnit;
        importer.mipmapEnabled = false;
        importer.alphaIsTransparency = true;
        importer.wrapMode = TextureWrapMode.Clamp;
        importer.filterMode = FilterMode.Bilinear;
        importer.textureCompression = TextureImporterCompression.Uncompressed;
        importer.npotScale = TextureImporterNPOTScale.None;
        importer.maxTextureSize = 4096;
        var settings = new TextureImporterSettings();
        importer.ReadTextureSettings(settings);
        settings.spriteMeshType = SpriteMeshType.FullRect;
        importer.SetTextureSettings(settings);

        var factory = new SpriteDataProviderFactories();
        factory.Init();
        var provider = factory.GetSpriteEditorDataProviderFromObject(importer);
        provider.InitSpriteEditorDataProvider();

        var rects = new List<SpriteRect>();
        for (int i = 0; i < a.frames; i++)
            rects.Add(new SpriteRect
            {
                name = $"slime_{a.name}_{i:00}",
                spriteID = GUID.Generate(),
                rect = new Rect(i * meta.cellWidth, 0, meta.cellWidth, meta.cellHeight),
                alignment = SpriteAlignment.Custom,
                pivot = new Vector2(meta.pivotX, meta.pivotY)
            });
        provider.SetSpriteRects(rects.ToArray());
        var ids = provider.GetDataProvider<ISpriteNameFileIdDataProvider>();
        var pairs = new List<SpriteNameFileIdPair>();
        foreach (var r in rects) pairs.Add(new SpriteNameFileIdPair(r.name, r.spriteID));
        ids.SetNameFileIdPairs(pairs);
        provider.Apply();
        importer.SaveAndReimport();

        var found = new List<Sprite>();
        foreach (var o in AssetDatabase.LoadAllAssetsAtPath(path))
            if (o is Sprite s) found.Add(s);
        found.Sort((x, y) => x.rect.x.CompareTo(y.rect.x));
        if (found.Count != a.frames) throw new Exception($"{path}: expected {a.frames} sprites, got {found.Count}");
        return found.ToArray();
    }

    static AnimationClip Clip(Anim a, Sprite[] sprites)
    {
        var clip = new AnimationClip { frameRate = a.fps };
        // One extra key holds the last frame for its full duration.
        var keys = new ObjectReferenceKeyframe[sprites.Length + 1];
        for (int i = 0; i <= sprites.Length; i++)
            keys[i] = new ObjectReferenceKeyframe { time = i / a.fps, value = sprites[Mathf.Min(i, sprites.Length - 1)] };
        keys[sprites.Length].time = (sprites.Length - 0.01f) / a.fps;
        AnimationUtility.SetObjectReferenceCurve(clip, EditorCurveBinding.PPtrCurve("", typeof(SpriteRenderer), "m_Sprite"), keys);
        var settings = AnimationUtility.GetAnimationClipSettings(clip);
        settings.loopTime = a.loop;
        AnimationUtility.SetAnimationClipSettings(clip, settings);
        AssetDatabase.CreateAsset(clip, $"{Generated}/slime_{a.name}.anim");
        return clip;
    }

    static GameObject BuildPrefab(AnimatorController controller, Sprite first)
    {
        var go = new GameObject("Slime");
        var body = go.AddComponent<Rigidbody2D>();
        body.freezeRotation = true;
        body.gravityScale = 0; // SlimeController applies its own gravity
        body.interpolation = RigidbodyInterpolation2D.Interpolate;
        body.collisionDetectionMode = CollisionDetectionMode2D.Continuous;
        var box = go.AddComponent<BoxCollider2D>();
        box.size = new Vector2(1.1f, 0.75f);
        box.offset = new Vector2(0, 0.375f); // origin sits on the ground line, like the sprite pivot

        var view = new GameObject("View");
        view.transform.SetParent(go.transform, false);
        var renderer = view.AddComponent<SpriteRenderer>();
        renderer.sprite = first;
        renderer.sortingOrder = 10;
        view.AddComponent<Animator>().runtimeAnimatorController = controller;
        go.AddComponent<SlimeController>();

        var prefab = PrefabUtility.SaveAsPrefabAsset(go, PrefabPath);
        UnityEngine.Object.DestroyImmediate(go);
        return prefab;
    }

    static void BuildScene(GameObject prefab)
    {
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

        var cam = new GameObject("Main Camera") { tag = "MainCamera" }.AddComponent<Camera>();
        cam.orthographic = true;
        cam.orthographicSize = 4.5f;
        cam.clearFlags = CameraClearFlags.SolidColor;
        cam.backgroundColor = new Color32(57, 76, 119, 255); // sampled from the reference
        cam.transform.position = new Vector3(0, 2.5f, -10);
        cam.gameObject.AddComponent<FollowCamera>();

        var block = BlockSprite();
        Block(block, "Ground", 0, -2f, 44, 4);
        Block(block, "WallLeft", -22.5f, 4, 1, 16);
        Block(block, "WallRight", 22.5f, 4, 1, 16);
        Block(block, "Step1", 5, 1.0f, 3.5f, 0.6f);
        Block(block, "Step2", 10, 2.4f, 3f, 0.6f);
        Block(block, "Step3", 15, 3.6f, 3f, 0.6f);
        Block(block, "Ledge", -8, 1.6f, 5f, 0.6f);
        Block(block, "Pillar", -15, 0.5f, 2f, 1f);

        var slime = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        slime.transform.position = new Vector3(-2, 0.01f, 0);
        cam.GetComponent<FollowCamera>().target = slime.transform;

        EditorSceneManager.SaveScene(scene, ScenePath);
        EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(ScenePath, true) };
    }

    static Sprite BlockSprite()
    {
        string path = Generated + "/block.png";
        var tex = new Texture2D(8, 8, TextureFormat.RGBA32, false);
        var px = new Color32[64];
        for (int i = 0; i < 64; i++) px[i] = Color.white;
        tex.SetPixels32(px);
        File.WriteAllBytes(path, tex.EncodeToPNG());
        AssetDatabase.ImportAsset(path);
        var importer = (TextureImporter)AssetImporter.GetAtPath(path);
        importer.textureType = TextureImporterType.Sprite;
        importer.spriteImportMode = SpriteImportMode.Single;
        importer.spritePixelsPerUnit = 8;
        importer.SaveAndReimport();
        return AssetDatabase.LoadAssetAtPath<Sprite>(path);
    }

    static void Block(Sprite sprite, string name, float x, float y, float w, float h)
    {
        var go = new GameObject(name);
        go.transform.position = new Vector3(x, y, 0);
        go.transform.localScale = new Vector3(w, h, 1);
        var r = go.AddComponent<SpriteRenderer>();
        r.sprite = sprite;
        r.color = Color.black; // black level geometry: the hardest background for this character
        go.AddComponent<BoxCollider2D>().size = Vector2.one;
    }

    public static void BuildMac()
    {
        Rebuild();
        PlayerSettings.productName = "SlimeDemo";
        PlayerSettings.companyName = "SlimeTest";
        PlayerSettings.fullScreenMode = FullScreenMode.Windowed;
        PlayerSettings.defaultScreenWidth = 1280;
        PlayerSettings.defaultScreenHeight = 720;
        PlayerSettings.resizableWindow = true;
        PlayerSettings.runInBackground = true;
        var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
        {
            scenes = new[] { ScenePath },
            locationPathName = "../Builds/SlimeDemo.app",
            target = BuildTarget.StandaloneOSX
        });
        if (report.summary.result != BuildResult.Succeeded)
            throw new Exception("Build failed: " + report.summary.result);
        Debug.Log("[SlimeSetup] build succeeded");
    }
}
