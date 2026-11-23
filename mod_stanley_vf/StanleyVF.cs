// StanleyVF — doublage français de The Stanley Parable: Ultra Deluxe (mod MelonLoader).
//
// Principe (voir docs\09_reintegration_jeu.md) :
//  * Voix : quand le jeu demande le son d'une réplique (ChoreographedEvent.GetAudioClip), si le fichier
//    Mods\StanleyVF\voix\voice_<nom>.ogg existe, on renvoie notre son à la place de l'anglais.
//    Le jeu attend la durée de NOTRE son avant d'enchaîner et cale le sous-titre dessus.
//  * Sous-titres : si la langue est le français et que Mods\StanleyVF\sous_titres_fr.json contient la clé,
//    LocalizationManager.TryGetTranslation renvoie notre texte (balises <split=…> comprises).
//  * Aucun fichier du jeu n'est modifié. Sans fichier FR pour une réplique, l'anglais est conservé.
using System;
using System.Collections.Generic;
using System.IO;
using HarmonyLib;
using I2.Loc;
using MelonLoader;
using MelonLoader.Utils;
using NVorbis;
using UnityEngine;

[assembly: MelonInfo(typeof(StanleyVF.ModVF), "Stanley VF", "0.1.1", "Doublage FR (fan)")]
[assembly: MelonGame("Crows Crows Crows", "The Stanley Parable: Ultra Deluxe")]

namespace StanleyVF
{
    public class ModVF : MelonMod
    {
        internal static ModVF Instance;
        internal static string Dossier;
        internal static readonly Dictionary<string, string> Fichiers = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        internal static readonly Dictionary<string, AudioClip> Cache = new Dictionary<string, AudioClip>(StringComparer.OrdinalIgnoreCase);
        internal static readonly LinkedList<string> OrdreCache = new LinkedList<string>();
        internal static Dictionary<string, string> SousTitres = new Dictionary<string, string>();
        internal static MelonPreferences_Entry<bool> VoixActives, SousTitresActifs, Journal;
        const int CACHE_MAX = 80;   // nombre de répliques décodées gardées en mémoire

        public override void OnInitializeMelon()
        {
            Instance = this;
            var cat = MelonPreferences.CreateCategory("StanleyVF", "Stanley VF");
            VoixActives = cat.CreateEntry("VoixFrancaises", true, "Remplacer les voix anglaises par les voix françaises");
            SousTitresActifs = cat.CreateEntry("SousTitresModifies", true, "Utiliser les sous-titres FR ajustés au doublage");
            Journal = cat.CreateEntry("JournalDetaille", true, "Écrire chaque réplique remplacée dans le journal MelonLoader");

            Dossier = Path.Combine(MelonEnvironment.ModsDirectory, "StanleyVF");
            var voix = Path.Combine(Dossier, "voix");
            if (Directory.Exists(voix))
                foreach (var f in Directory.GetFiles(voix, "*.ogg"))
                    Fichiers[Path.GetFileNameWithoutExtension(f)] = f;

            var json = Path.Combine(Dossier, "sous_titres_fr.json");
            if (File.Exists(json))
            {
                // Newtonsoft.Json (fourni par MelonLoader) échoue sur ce Mono (« Operation is not supported on this platform ») :
                // on lit nous-mêmes ce JSON simple (un objet { "clé": "texte", … }).
                try { SousTitres = JsonSimple.LireObjetTextes(File.ReadAllText(json)); }
                catch (Exception e) { LoggerInstance.Error("sous_titres_fr.json illisible : " + e.Message); }
            }
            LoggerInstance.Msg($"{Fichiers.Count} voix françaises et {SousTitres.Count} sous-titre(s) ajusté(s) trouvés dans {Dossier}");
        }

        /// <summary>Notre AudioClip pour ce nom de son ("voice_Intro_1_00"), ou null si absent.</summary>
        internal static AudioClip Obtenir(string nom)
        {
            if (!VoixActives.Value || string.IsNullOrEmpty(nom) || !Fichiers.TryGetValue(nom, out var chemin))
                return null;
            if (Cache.TryGetValue(nom, out var clip) && clip != null)
            {
                OrdreCache.Remove(nom); OrdreCache.AddLast(nom);
                return clip;
            }
            try
            {
                clip = DecoderOgg(nom, chemin);
            }
            catch (Exception e)
            {
                Instance.LoggerInstance.Error($"Impossible de lire {chemin} : {e.Message}");
                Fichiers.Remove(nom);   // on n'insiste pas : l'anglais sera joué
                return null;
            }
            Cache[nom] = clip;
            OrdreCache.AddLast(nom);
            while (OrdreCache.Count > CACHE_MAX)
            {
                var ancien = OrdreCache.First.Value;
                OrdreCache.RemoveFirst();
                if (Cache.TryGetValue(ancien, out var c) && c != null) UnityEngine.Object.Destroy(c);
                Cache.Remove(ancien);
            }
            return clip;
        }

        static AudioClip DecoderOgg(string nom, string chemin)
        {
            using (var lecteur = new VorbisReader(chemin))
            {
                int canaux = lecteur.Channels, frequence = lecteur.SampleRate;
                var echantillons = new List<float>((int)Math.Max(1, lecteur.TotalSamples) * canaux);
                var tampon = new float[frequence * canaux];
                int lus;
                while ((lus = lecteur.ReadSamples(tampon, 0, tampon.Length)) > 0)
                    for (int i = 0; i < lus; i++) echantillons.Add(tampon[i]);
                var donnees = echantillons.ToArray();
                var clip = AudioClip.Create(nom, donnees.Length / canaux, canaux, frequence, false);
                clip.SetData(donnees, 0);
                return clip;
            }
        }

        internal static string NomDuSon(ChoreographedEvent ev)
        {
            if (ev == null || ev.Clip == null) return null;
            return ChoreoMaster.GetAssetBundleFilenameFromVoiceClip(ev.Clip, PlatformSettings.GetCurrentRunningPlatform(), BucketController.HASBUCKET);
        }
    }

    /// <summary>Lecteur JSON minimal : un seul objet dont toutes les valeurs sont des chaînes.</summary>
    static class JsonSimple
    {
        public static Dictionary<string, string> LireObjetTextes(string s)
        {
            var d = new Dictionary<string, string>();
            int i = 0;
            Espaces(s, ref i); Attendre(s, ref i, '{'); Espaces(s, ref i);
            if (i < s.Length && s[i] == '}') return d;
            while (true)
            {
                Espaces(s, ref i); var cle = Chaine(s, ref i);
                Espaces(s, ref i); Attendre(s, ref i, ':');
                Espaces(s, ref i); d[cle] = Chaine(s, ref i);
                Espaces(s, ref i);
                if (s[i] == ',') { i++; continue; }
                Attendre(s, ref i, '}');
                return d;
            }
        }
        static void Espaces(string s, ref int i) { while (i < s.Length && char.IsWhiteSpace(s[i])) i++; }
        static void Attendre(string s, ref int i, char c)
        {
            if (i >= s.Length || s[i] != c) throw new FormatException($"'{c}' attendu à la position {i}");
            i++;
        }
        static string Chaine(string s, ref int i)
        {
            Attendre(s, ref i, '"');
            var sb = new System.Text.StringBuilder();
            while (s[i] != '"')
            {
                char c = s[i++];
                if (c != '\\') { sb.Append(c); continue; }
                char e = s[i++];
                switch (e)
                {
                    case 'n': sb.Append('\n'); break;
                    case 't': sb.Append('\t'); break;
                    case 'r': sb.Append('\r'); break;
                    case 'b': sb.Append('\b'); break;
                    case 'f': sb.Append('\f'); break;
                    case 'u': sb.Append((char)Convert.ToInt32(s.Substring(i, 4), 16)); i += 4; break;
                    default: sb.Append(e); break;   // \" \\ \/
                }
            }
            i++;
            return sb.ToString();
        }
    }

    // ---- Voix : on remplace le son renvoyé au moment de jouer la réplique
    [HarmonyPatch(typeof(ChoreographedEvent), nameof(ChoreographedEvent.GetAudioClip))]
    static class PatchVoix
    {
        static void Postfix(ChoreographedEvent __instance, ref AudioClip __result)
        {
            var nom = ModVF.NomDuSon(__instance);
            var fr = ModVF.Obtenir(nom);
            if (fr == null) return;
            if (ModVF.Journal.Value) ModVF.Instance.LoggerInstance.Msg($"Voix FR : {nom} ({fr.length:0.00} s)");
            __result = fr;
        }
    }

    // ---- Préchargement : on décode notre fichier dès que le jeu prépare la réplique (évite un à-coup au moment de jouer)
    [HarmonyPatch(typeof(ChoreographedEvent), nameof(ChoreographedEvent.PreloadAudioClips))]
    static class PatchPrechargement
    {
        static void Postfix(ChoreographedEvent __instance) => ModVF.Obtenir(ModVF.NomDuSon(__instance));
    }

    [HarmonyPatch(typeof(ChoreographedEvent), nameof(ChoreographedEvent.StartPreloadOfDynamicClip))]
    static class PatchPrechargementDynamique
    {
        static void Postfix(ChoreographedEvent __instance) => ModVF.Obtenir(ModVF.NomDuSon(__instance));
    }

    // ---- Sous-titres : textes FR ajustés au doublage (seulement si la langue du jeu est le français)
    [HarmonyPatch(typeof(LocalizationManager), nameof(LocalizationManager.TryGetTranslation))]
    static class PatchSousTitres
    {
        static bool Prefix(string Term, ref string Translation, ref bool __result)
        {
            if (!ModVF.SousTitresActifs.Value || Term == null || ModVF.SousTitres.Count == 0) return true;
            var code = LocalizationManager.CurrentLanguageCode;
            if (code == null || !code.StartsWith("fr", StringComparison.OrdinalIgnoreCase)) return true;
            if (!ModVF.SousTitres.TryGetValue(Term, out var texte)) return true;
            Translation = texte;
            __result = true;
            return false;   // on saute la traduction d'origine
        }
    }
}
