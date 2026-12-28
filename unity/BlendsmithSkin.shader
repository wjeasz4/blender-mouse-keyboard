// Optional. Human skin for phones: light goes a little way into it, so shadow edges turn soft and reddish instead of grey,
// and it shines in two layers (skin and the thin oil on it). Works with URP and with the Built-in pipeline.
// BlenderModelsImporter.cs gives it to every material whose name ends in _Skin_baked.
Shader "Blendsmith/Skin"
{
    Properties
    {
        [MainTexture] _MainTex ("Color", 2D) = "white" {}
        [MainColor] _Color ("Tint", Color) = (1,1,1,1)
        [Normal] _BumpMap ("Normal", 2D) = "bump" {}
        _MetallicGlossMap ("Mask (smoothness in alpha)", 2D) = "grey" {}
        _Depth ("How far light goes in", Range(0,1)) = .5
        _DepthColor ("Color inside", Color) = (1,.32,.18,1)
        _Oil ("Shine", Range(0,2)) = 1
    }

    SubShader
    {
        PackageRequirements { "com.unity.render-pipelines.universal" }
        Tags { "RenderPipeline"="UniversalPipeline" "RenderType"="Opaque" "Queue"="Geometry" }
        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        TEXTURE2D(_MainTex); SAMPLER(sampler_MainTex); TEXTURE2D(_BumpMap); SAMPLER(sampler_BumpMap); TEXTURE2D(_MetallicGlossMap); SAMPLER(sampler_MetallicGlossMap);
        CBUFFER_START(UnityPerMaterial)
        float4 _MainTex_ST; half4 _Color; half4 _DepthColor; half _Depth; half _Oil;
        CBUFFER_END
        ENDHLSL

        Pass
        {
            Tags { "LightMode"="UniversalForward" }
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS
            #pragma multi_compile _ _CLUSTER_LIGHT_LOOP
            #pragma multi_compile _ _FORWARD_PLUS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT
            #pragma multi_compile_fog
            #pragma multi_compile_instancing
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            struct A { float4 p : POSITION; float3 n : NORMAL; float4 t : TANGENT; float2 uv : TEXCOORD0; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct V { float4 cs : SV_POSITION; float2 uv : TEXCOORD0; float3 ws : TEXCOORD1; float3 n : TEXCOORD2; float4 t : TEXCOORD3; float fog : TEXCOORD4; UNITY_VERTEX_OUTPUT_STEREO };

            V Vert(A i)
            {
                V o; UNITY_SETUP_INSTANCE_ID(i); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.ws = TransformObjectToWorld(i.p.xyz); o.cs = TransformWorldToHClip(o.ws);
                o.n = TransformObjectToWorldNormal(i.n); o.t = float4(TransformObjectToWorldDir(i.t.xyz), i.t.w * GetOddNegativeScale());
                o.uv = TRANSFORM_TEX(i.uv, _MainTex); o.fog = ComputeFogFactor(o.cs.z);
                return o;
            }

            half3 Lit(Light g, half3 c, float3 n, float3 soft, float3 v, half s)
            {
                float shadow = g.shadowAttenuation;
                float3 w = _DepthColor.rgb * _Depth * .5;
                float3 d = float3(dot(normalize(lerp(n, soft, .75 * _Depth)), g.direction), dot(normalize(lerp(n, soft, .35 * _Depth)), g.direction), dot(n, g.direction));
                d = saturate((d + w) / (1 + w)) * pow(max(shadow, 1e-4), 1 - .55 * _DepthColor.rgb * _Depth);
                float3 h = normalize(g.direction + v);
                float nl = saturate(dot(n, g.direction)), nh = saturate(dot(n, h)), lh = saturate(dot(g.direction, h)), spec = 0;
                for (int i = 0; i < 2; i++)
                {
                    float r = 1 - s * (i ? 1.18 : .82), a = max(r * r, .02), a2 = a * a, q = nh * nh * (a2 - 1) + 1.0001;
                    spec += (i ? .35 : .65) * a2 / (q * q * max(.1, lh * lh) * (a * 4 + 2));
                }
                return g.color * g.distanceAttenuation * (c * d + min(spec, 40) * .032 * _Oil * nl * shadow);
            }

            half4 Frag(V i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                half3 c = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, i.uv).rgb * _Color.rgb;
                half s = SAMPLE_TEXTURE2D(_MetallicGlossMap, sampler_MetallicGlossMap, i.uv).a;
                half3 t = UnpackNormal(SAMPLE_TEXTURE2D(_BumpMap, sampler_BumpMap, i.uv));
                float3 soft = normalize(i.n), b = cross(soft, i.t.xyz) * i.t.w;
                float3 n = normalize(t.x * i.t.xyz + t.y * b + t.z * soft), v = GetWorldSpaceNormalizeViewDir(i.ws);
                half3 o = c * SampleSH(normalize(lerp(n, soft, .4 * _Depth)));
                half f = .032 + (max(s, .032) - .032) * Pow4(1 - saturate(dot(n, v)));
                o += GlossyEnvironmentReflection(reflect(-v, n), 1 - s, 1) * f * _Oil;
                o += Lit(GetMainLight(TransformWorldToShadowCoord(i.ws)), c, n, soft, v, s);
                #if defined(_ADDITIONAL_LIGHTS)
                InputData inputData = (InputData)0; inputData.positionWS = i.ws; inputData.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.cs);
                uint count = GetAdditionalLightsCount();
                #if USE_CLUSTER_LIGHT_LOOP
                for (uint k = 0; k < min(URP_FP_DIRECTIONAL_LIGHTS_COUNT, MAX_VISIBLE_LIGHTS); k++) o += Lit(GetAdditionalLight(k, i.ws, half4(1,1,1,1)), c, n, soft, v, s);
                #endif
                LIGHT_LOOP_BEGIN(count)
                    o += Lit(GetAdditionalLight(lightIndex, i.ws, half4(1,1,1,1)), c, n, soft, v, s);
                LIGHT_LOOP_END
                #endif
                return half4(MixFog(o, i.fog), 1);
            }
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster" Tags { "LightMode"="ShadowCaster" } ColorMask 0
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            float3 _LightDirection, _LightPosition;
            float4 Vert(float4 p : POSITION, float3 n : NORMAL) : SV_POSITION
            {
                float3 w = TransformObjectToWorld(p.xyz);
                #if _CASTING_PUNCTUAL_LIGHT_SHADOW
                float3 l = normalize(_LightPosition - w);
                #else
                float3 l = _LightDirection;
                #endif
                float4 c = TransformWorldToHClip(ApplyShadowBias(w, TransformObjectToWorldNormal(n), l));
                #if UNITY_REVERSED_Z
                c.z = min(c.z, UNITY_NEAR_CLIP_VALUE);
                #else
                c.z = max(c.z, UNITY_NEAR_CLIP_VALUE);
                #endif
                return c;
            }
            half4 Frag() : SV_Target { return 0; }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly" Tags { "LightMode"="DepthOnly" } ColorMask R
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            float4 Vert(float4 p : POSITION) : SV_POSITION { return TransformObjectToHClip(p.xyz); }
            float Frag(float4 p : SV_POSITION) : SV_Target { return p.z; }
            ENDHLSL
        }

        Pass
        {
            Name "DepthNormals" Tags { "LightMode"="DepthNormals" }
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            struct V { float4 cs : SV_POSITION; float3 n : TEXCOORD0; };
            V Vert(float4 p : POSITION, float3 n : NORMAL) { V o; o.cs = TransformObjectToHClip(p.xyz); o.n = TransformObjectToWorldNormal(n); return o; }
            half4 Frag(V i) : SV_Target { return half4(normalize(i.n), 0); }
            ENDHLSL
        }
    }

    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }
        CGPROGRAM
        #pragma surface Surf Skin fullforwardshadows addshadow
        #pragma target 3.0
        sampler2D _MainTex, _BumpMap, _MetallicGlossMap;
        half4 _Color, _DepthColor; half _Depth, _Oil;
        struct Input { float2 uv_MainTex; float3 viewDir; float3 worldRefl; float3 worldNormal; INTERNAL_DATA };
        struct Out { half3 Albedo; half3 Normal; half3 Emission; half Alpha; half Specular; half3 Soft; };

        half4 LightingSkin(Out o, half3 l, half3 v, half atten)
        {
            float3 w = _DepthColor.rgb * _Depth * .5, n = normalize(o.Normal), soft = normalize(o.Soft);
            float3 d = float3(dot(normalize(lerp(n, soft, .75 * _Depth)), l), dot(normalize(lerp(n, soft, .35 * _Depth)), l), dot(n, l));
            d = saturate((d + w) / (1 + w)) * pow(max(atten, 1e-4), 1 - .55 * _DepthColor.rgb * _Depth);
            float3 h = normalize(l + v);
            float nl = saturate(dot(n, l)), nh = saturate(dot(n, h)), lh = saturate(dot(l, h)), spec = 0;
            for (int i = 0; i < 2; i++)
            {
                float r = 1 - o.Specular * (i ? 1.18 : .82), a = max(r * r, .02), a2 = a * a, q = nh * nh * (a2 - 1) + 1.0001;
                spec += (i ? .35 : .65) * a2 / (q * q * max(.1, lh * lh) * (a * 4 + 2));
            }
            return half4(_LightColor0.rgb * (o.Albedo * d + min(spec, 40) * .032 * _Oil * nl * atten), 1);
        }

        void Surf(Input i, inout Out o)
        {
            o.Albedo = tex2D(_MainTex, i.uv_MainTex).rgb * _Color.rgb;
            o.Specular = tex2D(_MetallicGlossMap, i.uv_MainTex).a;
            o.Normal = UnpackNormal(tex2D(_BumpMap, i.uv_MainTex));
            o.Soft = WorldNormalVector(i, float3(0, 0, 1));
            half f = .032 + (o.Specular - .032) * pow(1 - saturate(dot(normalize(i.viewDir), o.Normal)), 4);
            half r = 1 - o.Specular;
            half4 e = UNITY_SAMPLE_TEXCUBE_LOD(unity_SpecCube0, WorldReflectionVector(i, o.Normal), r * (1.7 - .7 * r) * 6);
            o.Emission = DecodeHDR(e, unity_SpecCube0_HDR) * f * _Oil;
            o.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
