// Public presentation of the project: what it is, what it shows, how it is built, and what is honest about it.
// No tracking, no external asset (strict CSP). All figures come from the seeded, fictional demo database.
import { Link } from "../app/router";

const GITHUB = "https://github.com/elkouaym/smartlogistics";

const SCREENS = [
  {
    file: "tableau-de-bord",
    title: "Un tableau de bord qui répond d'abord",
    text: "Taux de livraison, taux de retour, coût par colis livré et marge, comparés à la période précédente, avec les alertes du jour à côté.",
    alt: "Tableau de bord SmartLogistics : indicateurs, résultat des colis par jour et alertes",
  },
  {
    file: "analyse-retours",
    title: "Comprendre un taux de retour avant de blâmer",
    text: "Un livreur qui revient souvent est comparé aux autres à portefeuille identique : secteurs, vendeurs et catégories de colis sont pris en compte.",
    alt: "Analyse des retours par livreur avec taux de retour, délais et niveau d'alerte",
  },
  {
    file: "tournees",
    title: "Des tournées préparées par secteur",
    text: "Les colis prêts sont groupés par quartier, un livreur est suggéré, et la capacité du véhicule est vérifiée avant le départ.",
    alt: "Planification des tournées par agence et par secteur",
  },
] as const;

const FACTS = [
  { value: "23 542", label: "colis dans la base de démonstration" },
  { value: "5", label: "agences, 30 secteurs, 20 livreurs" },
  { value: "120", label: "tests automatiques côté serveur" },
] as const;

export function PresentationPage() {
  return (
    <div className="pres">
      <section className="pres-hero" aria-labelledby="pres-title">
        <span className="pres-ghost" aria-hidden="true">LIVRÉ</span>
        <div className="pres-hero-in">
          <h1 id="pres-title">Livraison payée à la livraison : voir où l'argent se perd, et pourquoi.</h1>
          <p>
            SmartLogistics suit chaque colis, prépare les tournées, rapproche la caisse des livreurs et explique d'où viennent les retours.
            Projet de démonstration, toutes les données sont fictives.
          </p>
          <div className="pres-actions">
            <Link to="/" className="btn pres-cta">Essayer la démo</Link>
            <a className="btn pres-ghost-btn" href={GITHUB} rel="noopener noreferrer">Voir le code sur GitHub</a>
          </div>
        </div>
      </section>

      <section className="pres-facts" aria-label="Chiffres de la base de démonstration">
        {FACTS.map((f) => (
          <div key={f.label}>
            <div className="pres-fact-v">{f.value}</div>
            <div className="pres-fact-l">{f.label}</div>
          </div>
        ))}
      </section>

      {SCREENS.map((s, i) => (
        <section key={s.file} className={`pres-block${i % 2 ? " flip" : ""}`}>
          <div className="pres-text">
            <h2>{s.title}</h2>
            <p>{s.text}</p>
          </div>
          <img src={`/presentation/${s.file}.webp`} alt={s.alt} width={1200} height={720} loading="lazy" />
        </section>
      ))}

      <section className="pres-two">
        <div>
          <h2>Construit pour être vérifié</h2>
          <ul>
            <li>Serveur Flask et base SQLite, interface React 19 en TypeScript.</li>
            <li>Politique de sécurité du contenu stricte : aucune ressource externe, aucun traceur.</li>
            <li>Mots de passe hachés (scrypt), jamais stockés en clair.</li>
            <li>Audit légal en 20 points documenté dans le dépôt.</li>
          </ul>
        </div>
        <div>
          <h2>Ce qu'il faut savoir</h2>
          <ul>
            <li>Les personnes, vendeurs, adresses et montants sont générés : aucune donnée réelle.</li>
            <li>Les numéros de téléphone utilisent une plage non attribuée (+212 000).</li>
            <li>Réalisé avec l'aide de Claude, l'IA d'Anthropic. Les commits concernés portent la mention « Assisted-by ».</li>
            <li>Projet étudiant, non commercial.</li>
          </ul>
        </div>
      </section>
    </div>
  );
}
