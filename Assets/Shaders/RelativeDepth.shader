Shader "Videing/RelativeDepth"
{
    Properties { _DepthNear ("Near", Float) = 0.1 _DepthFar ("Far", Float) = 100 }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }
        Pass
        {
            ZWrite On
            ZTest LEqual
            Cull Back
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            float _DepthNear, _DepthFar;
            struct appdata { float4 vertex : POSITION; };
            struct v2f { float4 position : SV_POSITION; float viewDepth : TEXCOORD0; };
            v2f vert(appdata input)
            {
                v2f output;
                output.position = UnityObjectToClipPos(input.vertex);
                output.viewDepth = -UnityObjectToViewPos(input.vertex).z;
                return output;
            }
            fixed4 frag(v2f input) : SV_Target
            {
                float relativeDepth = saturate((input.viewDepth - _DepthNear) / max(0.0001, _DepthFar - _DepthNear));
                return fixed4(relativeDepth, relativeDepth, relativeDepth, 1);
            }
            ENDCG
        }
    }
}
