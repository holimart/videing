using System;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;

namespace Videing.Editor
{
    /// <summary>Batch-safe audit for determining whether an imported character exposes usable limb transforms.</summary>
    public static class ImportedCharacterRigAudit
    {
        [MenuItem("Videing/Quality/Audit imported character rig")]
        public static void AuditImportedCharacterRig()
        {
            var modelPath = CommandLineValue("-modelPath") ?? "Assets/External/OGASpider/spider-animated.fbx";
            var output = CommandLineValue("-rigAuditOutput") ?? "../renders/imported-rig-audit.md";
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(modelPath);
            if (prefab == null) throw new InvalidOperationException($"Imported character model is missing: {modelPath}");
            var transforms = prefab.GetComponentsInChildren<Transform>(true);
            var limbCandidates = transforms.Where(transform => transform.name.IndexOf("leg", StringComparison.OrdinalIgnoreCase) >= 0 || transform.name.IndexOf("limb", StringComparison.OrdinalIgnoreCase) >= 0 || transform.name.IndexOf("foot", StringComparison.OrdinalIgnoreCase) >= 0).ToArray();
            var report = new StringBuilder();
            report.AppendLine("# Imported character rig audit\n");
            report.AppendLine($"Model: `{modelPath}`  ");
            report.AppendLine($"Transforms: **{transforms.Length}**  ");
            report.AppendLine($"Named limb candidates: **{limbCandidates.Length}**\n");
            report.AppendLine("| Path | Local position | Children |");
            report.AppendLine("|---|---|---:|");
            foreach (var transform in transforms)
                report.AppendLine($"| {HierarchyPath(transform, prefab.transform)} | {transform.localPosition.ToString("F3")} | {transform.childCount} |");
            report.AppendLine("\n## Result\n");
            report.AppendLine(limbCandidates.Length >= 8
                ? "- PASS Eight or more named limb candidates are available for an explicit gait controller."
                : "- WARNING RIG_LIMBS_UNDISCOVERABLE: fewer than eight named limb transforms were exposed. Do not claim an eight-leg procedural gait until an inspectable rig or a replacement animated asset is supplied.");
            output = System.IO.Path.GetFullPath(output);
            Directory.CreateDirectory(System.IO.Path.GetDirectoryName(output) ?? ".");
            File.WriteAllText(output, report.ToString());
            Debug.Log($"Imported rig audit wrote {output}; limbCandidates={limbCandidates.Length}");
        }

        private static string HierarchyPath(Transform transform, Transform root)
        {
            var names = new System.Collections.Generic.List<string>();
            for (var current = transform; current != null; current = current.parent)
            {
                names.Add(current.name);
                if (current == root) break;
            }
            names.Reverse();
            return string.Join("/", names);
        }

        private static string CommandLineValue(string flag)
        {
            var arguments = Environment.GetCommandLineArgs();
            for (var index = 0; index < arguments.Length - 1; index++)
                if (arguments[index] == flag) return arguments[index + 1];
            return null;
        }
    }
}
