// Privacy policy (with the cookie and storage list), terms of use and legal notice.
// Written for the demo; the operator of a real deployment must replace the publisher details.
import type { ReactNode } from "react";

import { Link } from "../app/router";
import { PageHeader } from "../components/ui";

const UPDATED = "20 décembre 2026";
const GITHUB = "https://github.com/elkouaym";

function LegalLayout({ title, intro, children }: { title: string; intro: string; children: ReactNode }) {
  return (
    <>
      <PageHeader title={title} description={`${intro} Dernière mise à jour : ${UPDATED}.`} />
      <article className="panel panel-body prose">{children}</article>
    </>
  );
}

export function PrivacyPage() {
  return (
    <LegalLayout title="Politique de confidentialité" intro="Quelles données SmartLogistics traite, pourquoi, combien de temps, et comment exercer vos droits.">
      <h2>Qui est responsable ?</h2>
      <p>
        SmartLogistics est un projet de démonstration non commercial réalisé par Mohamed Elkouay, étudiant en ingénierie logicielle à l'EMSI.
        Dans un déploiement réel, le responsable du traitement est la société de livraison qui exploite l'application : elle doit compléter cette page avec sa raison sociale et ses coordonnées.
      </p>
      <p>
        <strong>Version de démonstration :</strong> toutes les personnes, vendeurs, adresses et montants sont fictifs et générés automatiquement. Les numéros de téléphone utilisent une plage non attribuée (+212 000 …).
      </p>

      <h2>Données traitées et finalités</h2>
      <ul>
        <li><strong>Comptes des employés</strong> : nom, adresse e-mail professionnelle, rôle, agence. Le mot de passe n'est jamais stocké en clair (empreinte scrypt). Finalité : connexion et contrôle d'accès. Base : exécution du contrat de travail et intérêt légitime de l'entreprise à sécuriser ses outils.</li>
        <li><strong>Destinataires des colis</strong> : nom, téléphone et adresse de livraison, rien de plus. Finalité : livrer le colis et encaisser le montant dû. Base : exécution du contrat de transport.</li>
        <li><strong>Journal d'activité</strong> : qui a fait quelle action et quand (création de colis, clôture de tournée, suppression de dépense…). Finalité : traçabilité et sécurité. Les numéros de téléphone n'y figurent pas.</li>
      </ul>
      <p>Aucune donnée n'est vendue, utilisée à des fins publicitaires ou transmise à un tiers.</p>

      <h2>Durées de conservation</h2>
      <ul>
        <li>Comptes des employés : pendant la durée d'emploi, puis désactivation.</li>
        <li>Données des destinataires : durée fixée par l'exploitant. Nous recommandons 12 mois après la clôture du colis, puis l'anonymisation ; elle est disponible pour les administrateurs mais son déclenchement automatique doit être configuré par l'exploitant.</li>
        <li>Session de connexion : 8 heures au maximum.</li>
      </ul>

      <h2>Cookies et stockage dans le navigateur</h2>
      <p>SmartLogistics n'utilise que des éléments strictement nécessaires à son fonctionnement. Aucun cookie publicitaire ou de mesure d'audience, aucun script, police ou contenu chargé depuis un autre site. Aucun consentement n'est donc demandé.</p>
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr><th scope="col">Nom</th><th scope="col">Type</th><th scope="col">Rôle</th><th scope="col">Durée</th></tr>
          </thead>
          <tbody>
            <tr><td className="code">sl_session</td><td>Cookie (HttpOnly)</td><td>Maintenir la connexion</td><td>8 heures</td></tr>
            <tr><td className="code">sl_csrf</td><td>Cookie</td><td>Protéger les formulaires contre les requêtes falsifiées</td><td>8 heures</td></tr>
            <tr><td className="code">sl-theme</td><td>Stockage local</td><td>Retenir le thème clair ou sombre, seulement si vous en choisissez un</td><td>Jusqu'à ce que vous reveniez au thème de l'appareil</td></tr>
            <tr><td className="code">sl-filters</td><td>Stockage de session</td><td>Retenir la période et l'agence choisies</td><td>Fermeture de l'onglet</td></tr>
          </tbody>
        </table>
      </div>

      <h2>Vos droits</h2>
      <p>
        Conformément à la loi marocaine n° 09-08 (et au RGPD pour les personnes concernées dans l'Union européenne), vous pouvez demander l'accès à vos données, leur rectification, leur suppression ou vous opposer à leur traitement.
        Adressez votre demande à l'exploitant de l'application ; une réponse est apportée sous 30 jours au plus. Pour un destinataire, l'administrateur dispose d'une fonction d'anonymisation qui efface nom, téléphone et adresse sur tous ses colis.
        Au Maroc, vous pouvez saisir la Commission nationale de contrôle de la protection des données à caractère personnel (CNDP).
      </p>

      <h2>Sécurité</h2>
      <p>Accès par rôle et par agence, mots de passe hachés, limitation des tentatives de connexion, protection contre les requêtes falsifiées et en-têtes de sécurité stricts. En production, l'application doit être servie en HTTPS.</p>

      <h2>Mineurs</h2>
      <p>SmartLogistics est un outil professionnel réservé aux employés majeurs. Aucune donnée concernant des enfants n'est collectée intentionnellement.</p>
    </LegalLayout>
  );
}

export function TermsPage() {
  return (
    <LegalLayout title="Conditions d'utilisation" intro="Règles d'usage de SmartLogistics.">
      <h2>Objet</h2>
      <p>SmartLogistics est un outil interne de gestion des livraisons en paiement à la livraison : colis, tournées, retours, réclamations et rentabilité. La présente version est une démonstration à but pédagogique, fournie sans garantie.</p>

      <h2>Accès</h2>
      <ul>
        <li>Les comptes sont créés par un administrateur pour des employés majeurs, à des fins professionnelles uniquement.</li>
        <li>Les identifiants sont personnels : ne les partagez pas. Signalez toute utilisation suspecte.</li>
        <li>Chaque rôle n'accède qu'à son périmètre : les dispatchers ne voient pas les données financières, les responsables ne voient que leur agence.</li>
      </ul>

      <h2>Bon usage des données</h2>
      <p>Ne saisissez que les informations nécessaires à la livraison ou au traitement d'une réclamation. Les données des destinataires sont confidentielles.</p>

      <h2>Indicateurs et analyse des retours</h2>
      <p>
        Les indicateurs sont des aides à la décision. L'analyse des retours décrit des associations observées sur une période, pas des causes démontrées.
        Elle ne doit pas servir, à elle seule, à sanctionner un livreur : vérifiez les situations sur le terrain et échangez avec les personnes concernées.
      </p>

      <h2>Paiements et remboursements</h2>
      <p>L'application ne propose aucun achat, abonnement ni paiement en ligne : aucune politique de remboursement ne s'applique. Les montants affichés sont des données d'exploitation (sommes à encaisser auprès des destinataires, frais facturés aux vendeurs).</p>

      <h2>Communications</h2>
      <p>SmartLogistics n'envoie ni lettre d'information ni e-mail commercial ; il n'y a donc rien à quoi se désabonner.</p>

      <h2>Licence</h2>
      <p>Le code source est distribué sous licence MIT. Voir les <Link to="/mentions-legales">mentions légales</Link>.</p>
    </LegalLayout>
  );
}

export function LegalNoticePage() {
  return (
    <LegalLayout title="Mentions légales" intro="Éditeur, hébergement, licences et crédits.">
      <h2>Éditeur</h2>
      <p>
        Mohamed Elkouay, étudiant en ingénierie logicielle à l'EMSI (Casablanca). Projet personnel non commercial réalisé pour un portfolio : il n'est rattaché à aucune société et ne dispose donc ni d'ICE ni de numéro de registre du commerce.
        Contact : <a href={GITHUB} rel="noopener noreferrer">profil GitHub</a>.
      </p>
      <p>Une entreprise qui exploite l'application doit indiquer ici sa raison sociale, son adresse, son ICE, son numéro de RC, un e-mail et un téléphone de contact.</p>

      <h2>Hébergement</h2>
      <p>L'application est auto-hébergée par l'exploitant. La version de démonstration fonctionne en local et ne fait appel à aucun hébergeur ni service tiers.</p>

      <h2>Licences et crédits</h2>
      <ul>
        <li>Code source : licence MIT.</li>
        <li>Police Fira Sans : © 2012-2015 The Mozilla Foundation et Telefonica S.A., SIL Open Font License 1.1, hébergée avec l'application.</li>
        <li>Icônes et logo : dessinés pour ce projet.</li>
        <li>Données : entièrement fictives, générées par le script de démonstration.</li>
      </ul>

      <h2>Accessibilité</h2>
      <p>L'interface vise le niveau AA des WCAG 2.1 : contrastes vérifiés dans les deux thèmes, navigation complète au clavier, statuts toujours accompagnés d'un texte, tableaux de données disponibles pour chaque graphique.</p>

      <h2>Utilisation de l'intelligence artificielle</h2>
      <p>Ce projet a été conçu et développé avec l'aide d'un assistant d'IA (Claude, d'Anthropic), sous la direction et la relecture de l'auteur.</p>
    </LegalLayout>
  );
}
