<?php
/**
 * Flash FM - agenda.flashfm.fr
 * Factures Pennylane automatiques pour les paiements du site (Bons Plans, partenariat, guide).
 *
 * - Activation automatique le 01/01/2027 à 0 h (heure de Paris). Avant : aucun effet sur les vrais paiements.
 * - Au passage d'une commande à « payée » : client retrouvé ou créé dans Pennylane, facture définitive créée
 *   (numérotation officielle), PDF récupéré et stocké hors du dossier public.
 * - À l'envoi des e-mails de ces formulaires : la facture Pennylane remplace le reçu Fluent PDF en pièce jointe.
 * - Contrôle : le total de la facture doit égaler le montant payé, sinon la facture reste en brouillon et
 *   agenda@flashfm.fr est prévenu. Une commande n'est jamais facturée deux fois (référence externe unique).
 * - Dépend du module flashfm-pennylane.php (clé d'accès et appels à l'API).
 */
if ( ! defined( 'ABSPATH' ) ) {
	return;
}

if ( ! class_exists( 'FlashFM_Pennylane_Factures' ) ) {

	final class FlashFM_Pennylane_Factures {

		const FORMS          = array( 4, 6, 8 );
		const TEMPLATE_ID    = 158871;
		const META_ID        = 'pennylane_invoice_id';
		const META_NUMBER    = 'pennylane_invoice_number';
		const META_PDF       = 'pennylane_invoice_pdf';
		const ALERT_EMAIL    = 'agenda@flashfm.fr';
		const EXT_PREFIX     = 'flashfm-site-ff';

		/** Libellé payé sur le site => produit Pennylane. */
		public static function products() {
			return array(
				4 => array(
					'Formule 1 semaine : 40 €'          => 7487919,
					'Formule 6 mois : 150 €'            => 103048925184,
					'Formule 1 an : 290 €'              => 121228128256,
					'Formule 1 semaine : 50 €'          => 122232000512,
					'Formule 6 mois : 180 €'            => 122232004608,
					'Formule 1 an : 340 €'              => 122232012800,
					'__option'                          => 79102656512,
				),
				6 => array(
					'Formule "Partenaire" : 250 €'         => 9751746,
					'Formule "Partenaire Premium" : 500 €' => 85081649152,
				),
				8 => array(
					'__guide' => 122231996416,
				),
			);
		}

		public static function subjects() {
			return array( 4 => 'Bons plans sorties', 6 => 'Partenariat Flash FM', 8 => 'Guide communication associations' );
		}

		public static function live_start() {
			return ( new DateTimeImmutable( '2027-01-01 00:00:00', new DateTimeZone( 'Europe/Paris' ) ) )->getTimestamp();
		}

		public static function is_live() {
			return class_exists( 'FlashFM_Pennylane' ) && FlashFM_Pennylane::has_key() && time() >= self::live_start();
		}

		public static function init() {
			add_action( 'fluentform/after_payment_status_change', array( __CLASS__, 'on_status' ), 20, 2 );
			add_filter( 'fluentform/email_attachments', array( __CLASS__, 'attachments' ), 99, 5 );
			add_filter( 'fluentform/shortcode_parser_callback_flashfm_pennylane_info', array( __CLASS__, 'smartcode_info' ), 10, 2 );
		}

		/* ---------- Déclencheurs ---------- */

		public static function on_status( $status, $submission ) {
			if ( 'paid' !== $status || ! $submission || ! in_array( (int) $submission->form_id, self::FORMS, true ) || ! self::is_live() ) {
				return;
			}
			self::invoice_entry( (int) $submission->id, false );
		}

		public static function attachments( $attachments, $notification, $formData, $entry, $form ) {
			if ( ! $entry || ! $form || ! in_array( (int) $form->id, self::FORMS, true ) || ! self::is_live() ) {
				return $attachments;
			}
			$pdf = \FluentForm\App\Helpers\Helper::getSubmissionMeta( $entry->id, self::META_PDF );
			if ( ! $pdf || ! is_readable( $pdf ) ) {
				return $attachments; // Pas de facture Pennylane : le reçu habituel reste joint (alerte déjà envoyée).
			}
			// Retire les reçus Fluent PDF (dossier FLUENT_PDF_TEMPLATES).
			$kept = array();
			foreach ( (array) $attachments as $a ) {
				$path = is_array( $a ) ? ( isset( $a[0] ) ? $a[0] : '' ) : (string) $a;
				if ( false === strpos( $path, 'FLUENT_PDF_TEMPLATES' ) ) {
					$kept[] = $a;
				}
			}
			// Client : facture Pennylane jointe. E-mails internes : aucun PDF, la facture est déjà dans
			// Pennylane (évite qu'elle soit importée une seconde fois à la main).
			$to_client = is_array( $notification ) && isset( $notification['sendTo']['type'] ) && 'field' === $notification['sendTo']['type'];
			if ( $to_client ) {
				$kept[] = $pdf;
			}
			return $kept;
		}

		/**
		 * Code {flashfm_pennylane_info} pour les e-mails internes.
		 * Avant le 01/01/2027 : vide (rien ne change). Ensuite : état de la facture Pennylane.
		 */
		public static function smartcode_info( $value, $parser ) {
			$form  = $parser::getForm();
			$entry = $parser::getEntry();
			if ( ! $form || ! $entry || ! in_array( (int) $form->id, self::FORMS, true ) || ! self::is_live() ) {
				return '';
			}
			return self::info_html( (int) $entry->id );
		}

		public static function info_html( $entry_id ) {
			$number = \FluentForm\App\Helpers\Helper::getSubmissionMeta( $entry_id, self::META_NUMBER );
			if ( $number ) {
				return '<p style="padding:10px;border:2px solid #2e7d32;color:#1b5e20"><strong>Facture ' . esc_html( $number ) . ' créée automatiquement dans Pennylane.</strong><br>Elle y est déjà enregistrée : ne pas l\'importer.</p>';
			}
			return '<p style="padding:10px;border:2px solid #c62828;color:#b71c1c"><strong>Facture Pennylane non créée automatiquement.</strong><br>Créer la facture dans Pennylane (voir l\'e-mail d\'alerte « Facture Pennylane à vérifier »).</p>';
		}

		/* ---------- Construction de la facture ---------- */

		/**
		 * Crée la facture Pennylane d'une commande payée.
		 * $draft = true : brouillon (tests), jamais finalisé.
		 * Retourne un compte rendu.
		 */
		public static function invoice_entry( $entry_id, $draft = true ) {
			$H     = '\FluentForm\App\Helpers\Helper';
			$entry = wpFluent()->table( 'fluentform_submissions' )->find( $entry_id );
			if ( ! $entry || ! in_array( (int) $entry->form_id, self::FORMS, true ) ) {
				return array( 'erreur' => 'commande introuvable ou formulaire non concerné' );
			}
			if ( ! $draft && $H::getSubmissionMeta( $entry_id, self::META_ID ) ) {
				return array( 'deja_facturee' => $H::getSubmissionMeta( $entry_id, self::META_NUMBER ) );
			}
			if ( 'paid' !== $entry->payment_status ) {
				return array( 'erreur' => 'commande non payée' );
			}
			$form_id = (int) $entry->form_id;
			$data    = json_decode( $entry->response, true );
			$report  = array( 'commande' => $entry_id, 'formulaire' => $form_id );

			// 1) Lignes.
			$lines = self::lines( $form_id, $entry, $data );
			if ( isset( $lines['erreur'] ) ) {
				return self::fail( $entry_id, $report + $lines );
			}
			$report['lignes'] = $lines['detail'];

			// 2) Contrôle du total.
			$paid     = round( ( (int) $entry->payment_total ) / 100, 2 );
			$expected = round( $lines['total_ttc'], 2 );
			$report['total_paye'] = $paid;
			$report['total_facture'] = $expected;
			$mismatch = abs( $paid - $expected ) > 0.01;
			if ( $mismatch ) {
				$draft = true;
				$report['alerte'] = 'Le total facturé ne correspond pas au montant payé : facture laissée en brouillon.';
			}

			// 3) Client.
			$customer = self::customer( $data, $draft );
			if ( isset( $customer['erreur'] ) ) {
				return self::fail( $entry_id, $report + $customer );
			}
			$report['client'] = $customer;

			// 4) Facture.
			$date = wp_date( 'Y-m-d', strtotime( $entry->updated_at . ' ' . wp_timezone_string() ) );
			$body = array(
				'date'                        => $date,
				'deadline'                    => $date,
				'customer_id'                 => (int) $customer['id'],
				'customer_invoice_template_id' => self::TEMPLATE_ID,
				'sale_type'                   => 'services',
				'currency'                    => 'EUR',
				'language'                    => 'fr_FR',
				'pdf_invoice_subject'         => self::subjects()[ $form_id ],
				'special_mention'             => 'Facture réglée par carte bancaire le ' . wp_date( 'd/m/Y', strtotime( $date ) ) . ' (paiement en ligne sur agenda.flashfm.fr).',
				'external_reference'          => self::EXT_PREFIX . $entry_id . ( $draft ? '-test-' . time() : '' ),
				'draft'                       => (bool) $draft,
				'invoice_lines'               => $lines['api'],
			);
			list( $code, $inv ) = FlashFM_Pennylane::request( 'POST', 'customer_invoices', $body );
			if ( ! in_array( $code, array( 200, 201 ), true ) || empty( $inv['id'] ) ) {
				return self::fail( $entry_id, $report + array( 'erreur' => 'création refusée (' . $code . ')', 'detail' => is_array( $inv ) ? wp_json_encode( $inv ) : (string) $inv ) );
			}
			$report['facture_id']     = $inv['id'];
			$report['brouillon']      = (bool) ( isset( $inv['draft'] ) ? $inv['draft'] : $draft );
			$report['numero']         = isset( $inv['invoice_number'] ) ? $inv['invoice_number'] : '';
			$report['montant_pennylane'] = isset( $inv['amount'] ) ? $inv['amount'] : null;

			if ( $draft ) {
				return $report; // Tests : rien n'est rattaché à la commande.
			}

			// 5) PDF de la facture définitive.
			$pdf = self::download_pdf( $inv, $entry_id );
			$H::setSubmissionMeta( $entry_id, self::META_ID, (string) $inv['id'], $form_id );
			$H::setSubmissionMeta( $entry_id, self::META_NUMBER, (string) $report['numero'], $form_id );
			if ( $pdf ) {
				$H::setSubmissionMeta( $entry_id, self::META_PDF, $pdf, $form_id );
				$report['pdf'] = basename( $pdf );
			} else {
				self::alert( $entry_id, 'Facture ' . $report['numero'] . ' créée, mais son PDF n\'a pas pu être récupéré : le client recevra le reçu habituel.' );
			}
			return $report;
		}

		private static function lines( $form_id, $entry, $data ) {
			$map   = self::products()[ $form_id ];
			$items = wpFluent()->table( 'fluentform_order_items' )->where( 'submission_id', $entry->id )->get();
			$api   = array();
			$detail = array();
			$total = 0.0;
			$add   = function ( $product_id, $qty, $description ) use ( &$api, &$detail, &$total ) {
				list( $c, $p ) = FlashFM_Pennylane::request( 'GET', 'products/' . $product_id );
				if ( 200 !== $c ) {
					return false;
				}
				$line = array( 'product_id' => (int) $product_id, 'quantity' => (float) $qty );
				if ( $description ) {
					$line['description'] = $description;
				}
				$api[]    = $line;
				$ttc      = round( (float) $p['price_before_tax'] * $qty * 1.2, 2 );
				$total   += $ttc;
				$detail[] = $p['label'] . ' x' . $qty . ' = ' . number_format( $ttc, 2, ',', ' ' ) . ' €';
				return true;
			};
			$event = trim( ( isset( $data['input_text_1'] ) ? $data['input_text_1'] : '' ) . ( ! empty( $data['datetime_1'] ) ? ' (' . $data['datetime_1'] . ')' : '' ) );

			foreach ( $items as $it ) {
				if ( 'custom-payment-amount' === $it->parent_holder ) {
					continue; // Ligne TVA : recalculée par Pennylane.
				}
				$pid = null;
				$qty = max( 1, (int) $it->quantity );
				$desc = '';
				if ( 8 === $form_id ) {
					$pid = $map['__guide'];
				} elseif ( 4 === $form_id && in_array( $it->parent_holder, array( 'payment_input_2', 'payment_input_3' ), true ) ) {
					$pid  = $map['__option'];
					$desc = $event ? 'Manifestation : ' . $event : '';
				} elseif ( isset( $map[ $it->item_name ] ) ) {
					$pid  = $map[ $it->item_name ];
					$desc = $event ? 'Manifestation : ' . $event : '';
					if ( 4 === $form_id ) {
						$depts = self::departments( $data );
						$desc .= ( $desc ? "\n" : '' ) . 'Diffusion : ' . ( $depts ? implode( ', ', $depts ) : $qty . ' département(s)' );
					}
				}
				if ( ! $pid ) {
					return array( 'erreur' => 'article sans produit Pennylane correspondant : ' . $it->item_name );
				}
				if ( ! $add( $pid, $qty, $desc ) ) {
					return array( 'erreur' => 'produit Pennylane inaccessible : ' . $pid );
				}
			}
			if ( ! $api ) {
				return array( 'erreur' => 'aucun article payé trouvé' );
			}
			return array( 'api' => $api, 'detail' => $detail, 'total_ttc' => $total );
		}

		/** Départements de la demande d'origine (lien de paiement avec référence). */
		private static function departments( $data ) {
			if ( empty( $data['flashfm_ref'] ) || ! class_exists( 'FlashFM_Payment_Links' ) ) {
				return array();
			}
			$cfg   = FlashFM_Payment_Links::configs()['agenda'];
			$entry = FlashFM_Payment_Links::entry_from_ref( $cfg, (string) $data['flashfm_ref'] );
			return $entry ? FlashFM_Payment_Links::order( $cfg, $entry['data'] )['depts'] : array();
		}

		/** Retrouve ou crée le client. */
		private static function customer( $data, $draft ) {
			$email = strtolower( trim( (string) ( isset( $data['email'] ) ? $data['email'] : '' ) ) );
			$asso  = trim( (string) ( isset( $data['input_text'] ) ? $data['input_text'] : '' ) );
			$first = trim( (string) ( isset( $data['names_1']['first_name'] ) ? $data['names_1']['first_name'] : '' ) );
			$last  = trim( (string) ( isset( $data['names_1']['last_name'] ) ? $data['names_1']['last_name'] : '' ) );
			$addr  = isset( $data['address_1'] ) ? (array) $data['address_1'] : array();
			$billing = array(
				'address'       => trim( ( isset( $addr['address_line_1'] ) ? $addr['address_line_1'] : '' ) . ' ' . ( isset( $addr['address_line_2'] ) ? $addr['address_line_2'] : '' ) ),
				'postal_code'   => (string) ( isset( $addr['zip'] ) ? $addr['zip'] : '' ),
				'city'          => (string) ( isset( $addr['city'] ) ? $addr['city'] : '' ),
				'country_alpha2' => 'FR',
			);
			if ( ! $email || '' === $billing['address'] || '' === $billing['city'] ) {
				return array( 'erreur' => 'coordonnées incomplètes (e-mail ou adresse)' );
			}
			$ext = 'flashfm-site-' . substr( md5( $email . '|' . strtolower( $asso ) ), 0, 16 );

			// Déjà créé par le site avec exactement les mêmes e-mail et nom ?
			$found = self::find_customers( 'external_reference', 'start_with', $ext );
			if ( 1 === count( $found ) ) {
				return array( 'id' => $found[0]['id'], 'origine' => 'existant (site)' );
			}
			// Rapprochement tolérant (fautes de frappe, accents, e-mail, téléphone, code postal).
			$match = self::match_customer( $asso ? $asso : trim( $first . ' ' . $last ), $email, self::phone_of( $data ), $billing['postal_code'] );
			if ( ! empty( $match['id'] ) ) {
				return array( 'id' => $match['id'], 'origine' => 'existant (' . $match['raison'] . ')', 'nom_pennylane' => $match['nom'] );
			}
			$ambiguous = ! empty( $match['ambigu'] ) ? $match['ambigu'] : array();
			if ( $asso ) {
				$path = 'company_customers';
				$body = array( 'name' => $asso, 'recipient' => trim( $first . ' ' . $last ), 'emails' => array( $email ), 'billing_address' => $billing, 'external_reference' => $ext, 'payment_conditions' => 'upon_receipt' );
			} else {
				$path = 'individual_customers';
				$body = array( 'first_name' => $first ? $first : '-', 'last_name' => $last ? $last : '-', 'emails' => array( $email ), 'billing_address' => $billing, 'external_reference' => $ext, 'payment_conditions' => 'upon_receipt' );
			}
			list( $c, $r ) = FlashFM_Pennylane::request( 'POST', $path, $body );
			if ( ! in_array( $c, array( 200, 201 ), true ) || empty( $r['id'] ) ) {
				// Réessai sans conditions de paiement (valeur éventuellement refusée).
				unset( $body['payment_conditions'] );
				list( $c, $r ) = FlashFM_Pennylane::request( 'POST', $path, $body );
			}
			if ( ! in_array( $c, array( 200, 201 ), true ) || empty( $r['id'] ) ) {
				return array( 'erreur' => 'création du client refusée (' . $c . ')', 'detail' => is_array( $r ) ? wp_json_encode( $r ) : (string) $r );
			}
			delete_transient( 'flashfm_pennylane_customers' );
			$out = array( 'id' => $r['id'], 'origine' => 'créé (' . $path . ')' );
			if ( $ambiguous ) {
				$out['doublon_possible'] = $ambiguous;
				if ( ! $draft && self::is_live() ) {
					wp_mail(
						self::ALERT_EMAIL,
						'[agenda.flashfm.fr] Client Pennylane à vérifier : doublon possible',
						'Un nouveau client « ' . $body[ isset( $body['name'] ) ? 'name' : 'last_name' ] . " » a été créé dans Pennylane.\n\nIl ressemble à plusieurs clients existants, sans certitude :\n- " . implode( "\n- ", $ambiguous ) . "\n\nSi c'est la même association, fusionnez ou corrigez les fiches dans Pennylane."
					);
				}
			}
			return $out;
		}

		/* ---------- Rapprochement des clients ---------- */

		/** Téléphone : saisi dans la demande d'origine (formulaires 3 et 5), via le lien de paiement. */
		private static function phone_of( $data ) {
			if ( ! empty( $data['phone'] ) ) {
				return (string) $data['phone'];
			}
			if ( empty( $data['flashfm_ref'] ) || ! class_exists( 'FlashFM_Payment_Links' ) ) {
				return '';
			}
			foreach ( FlashFM_Payment_Links::configs() as $cfg ) {
				$entry = FlashFM_Payment_Links::entry_from_ref( $cfg, (string) $data['flashfm_ref'] );
				if ( $entry && ! empty( $entry['data']['phone'] ) ) {
					return (string) $entry['data']['phone'];
				}
			}
			return '';
		}

		/** Nom normalisé : minuscules, sans accents ni ponctuation, sans mots vides. */
		public static function norm_name( $s ) {
			$s = strtolower( remove_accents( html_entity_decode( (string) $s, ENT_QUOTES, 'UTF-8' ) ) );
			$s = preg_replace( '/[^a-z0-9]+/', ' ', $s );
			$stop = array( 'de', 'du', 'des', 'la', 'le', 'les', 'l', 'd', 'et', 'a', 'au', 'aux', 'en', 'sur', 'association', 'asso', 'assoc' );
			$words = array_values( array_diff( array_filter( explode( ' ', $s ) ), $stop ) );
			return implode( ' ', $words );
		}

		public static function norm_phone( $s ) {
			$d = preg_replace( '/\D+/', '', (string) $s );
			if ( 0 === strpos( $d, '33' ) && 11 === strlen( $d ) ) {
				$d = '0' . substr( $d, 2 );
			}
			return strlen( $d ) >= 9 ? $d : '';
		}

		/** Ressemblance de deux noms normalisés, entre 0 et 1. */
		public static function similarity( $a, $b ) {
			if ( '' === $a || '' === $b ) {
				return 0.0;
			}
			if ( $a === $b ) {
				return 1.0;
			}
			$lev = 1 - levenshtein( substr( $a, 0, 255 ), substr( $b, 0, 255 ) ) / max( strlen( $a ), strlen( $b ) );
			similar_text( $a, $b, $pct );
			return max( $lev, $pct / 100 );
		}

		/**
		 * Le nom le plus court (au moins 3 mots significatifs) se retrouve-t-il dans le plus long,
		 * mot à mot, avec une faute de frappe tolérée par mot ?
		 * Ex. « amical laique palais vienne » dans « section lutte amicale laique palais vienne ».
		 */
		public static function contained( $a, $b, $min_words = 3, $same_count = false ) {
			$wa = array_values( array_filter( explode( ' ', $a ) ) );
			$wb = array_values( array_filter( explode( ' ', $b ) ) );
			if ( count( $wa ) > count( $wb ) ) {
				list( $wa, $wb ) = array( $wb, $wa );
			}
			if ( count( $wa ) < $min_words || ( $same_count && count( $wa ) !== count( $wb ) ) ) {
				return false;
			}
			foreach ( $wa as $w ) {
				$ok = false;
				foreach ( $wb as $x ) {
					if ( $w === $x || ( strlen( $w ) >= 4 && levenshtein( $w, $x ) <= 1 ) ) {
						$ok = true;
						break;
					}
				}
				if ( ! $ok ) {
					return false;
				}
			}
			return true;
		}

		/** Liste des clients Pennylane (champs utiles), gardée 6 h en cache. */
		public static function all_customers() {
			$cached = get_transient( 'flashfm_pennylane_customers' );
			if ( is_array( $cached ) ) {
				return $cached;
			}
			$all    = array();
			$cursor = null;
			$pages  = 0;
			do {
				list( $c, $r ) = FlashFM_Pennylane::request( 'GET', 'customers?limit=100' . ( $cursor ? '&cursor=' . rawurlencode( $cursor ) : '' ) );
				if ( 200 !== $c ) {
					return $all;
				}
				foreach ( (array) ( isset( $r['items'] ) ? $r['items'] : array() ) as $cu ) {
					$all[] = array(
						'id'     => $cu['id'],
						'name'   => (string) $cu['name'],
						'norm'   => self::norm_name( $cu['name'] ),
						'emails' => array_map( 'strtolower', (array) ( isset( $cu['emails'] ) ? $cu['emails'] : array() ) ),
						'phone'  => self::norm_phone( isset( $cu['phone'] ) ? $cu['phone'] : '' ),
						'cp'     => (string) ( isset( $cu['billing_address']['postal_code'] ) ? $cu['billing_address']['postal_code'] : '' ),
					);
				}
				$cursor = isset( $r['next_cursor'] ) ? $r['next_cursor'] : null;
				$pages++;
			} while ( $cursor && $pages < 50 );
			set_transient( 'flashfm_pennylane_customers', $all, 6 * HOUR_IN_SECONDS );
			return $all;
		}

		/**
		 * Cherche un client existant correspondant. Règles (une seule correspondance certaine exigée) :
		 * - même nom une fois normalisé (accents, majuscules, ponctuation, « association », « de »… ignorés) ;
		 * - même nom à une faute de frappe près par mot ET même code postal ;
		 * - nom inclus dans l'autre (au moins 3 mots) ET même code postal ;
		 * - même e-mail ou même téléphone ET nom assez proche (60 % ou plus) : un même contact
		 *   peut gérer plusieurs associations, l'e-mail seul ne suffit donc pas.
		 * Plusieurs candidats : aucun choix automatique (nouveau client + alerte « doublon possible »).
		 */
		public static function match_customer( $name, $email, $phone, $cp ) {
			$n     = self::norm_name( $name );
			$phone = self::norm_phone( $phone );
			$sure  = array();
			$maybe = array();
			foreach ( self::all_customers() as $cu ) {
				$sim    = self::similarity( $n, $cu['norm'] );
				$reason = '';
				if ( '' !== $n && $n === $cu['norm'] ) {
					$reason = 'même nom';
				} elseif ( '' !== $cp && $cp === $cu['cp'] && self::contained( $n, $cu['norm'], 1, true ) ) {
					$reason = 'même nom à une faute près par mot et même code postal';
				} elseif ( '' !== $cp && $cp === $cu['cp'] && self::contained( $n, $cu['norm'] ) ) {
					$reason = 'nom inclus dans l\'autre et même code postal';
				} elseif ( $sim >= 0.6 && $email && in_array( $email, $cu['emails'], true ) ) {
					$reason = 'même e-mail et nom proche';
				} elseif ( $sim >= 0.6 && $phone && $phone === $cu['phone'] ) {
					$reason = 'même téléphone et nom proche';
				} elseif ( $sim >= 0.8 ) {
					$maybe[] = $cu['name'] . ' (' . round( $sim * 100 ) . ' %' . ( $cu['cp'] ? ', ' . $cu['cp'] : '' ) . ')';
				}
				if ( $reason ) {
					$sure[ $cu['id'] ] = array( 'id' => $cu['id'], 'nom' => $cu['name'], 'raison' => $reason );
				}
			}
			if ( 1 === count( $sure ) ) {
				return reset( $sure );
			}
			if ( count( $sure ) > 1 ) {
				return array( 'ambigu' => array_map( function ( $s ) { return $s['nom'] . ' (' . $s['raison'] . ')'; }, array_values( $sure ) ) );
			}
			return $maybe ? array( 'ambigu' => array_slice( $maybe, 0, 5 ) ) : array();
		}

		private static function find_customers( $field, $op, $value ) {
			$filter = rawurlencode( wp_json_encode( array( array( 'field' => $field, 'operator' => $op, 'value' => $value ) ) ) );
			list( $c, $r ) = FlashFM_Pennylane::request( 'GET', 'customers?limit=5&filter=' . $filter );
			return 200 === $c && ! empty( $r['items'] ) ? $r['items'] : array();
		}

		private static function download_pdf( $inv, $entry_id ) {
			$url = isset( $inv['public_file_url'] ) ? $inv['public_file_url'] : '';
			for ( $i = 0; ! $url && $i < 3; $i++ ) {
				sleep( 2 );
				list( $c, $fresh ) = FlashFM_Pennylane::request( 'GET', 'customer_invoices/' . $inv['id'] );
				$url = 200 === $c && ! empty( $fresh['public_file_url'] ) ? $fresh['public_file_url'] : '';
			}
			if ( ! $url ) {
				return '';
			}
			$res = wp_remote_get( $url, array( 'timeout' => 30 ) );
			if ( is_wp_error( $res ) || 200 !== (int) wp_remote_retrieve_response_code( $res ) ) {
				return '';
			}
			$dir = dirname( ABSPATH ) . '/flashfm-private/factures';
			if ( ! is_dir( $dir ) ) {
				wp_mkdir_p( $dir );
			}
			$name = sanitize_file_name( 'Facture-Flash-FM-' . ( ! empty( $inv['invoice_number'] ) ? $inv['invoice_number'] : $entry_id ) . '.pdf' );
			$path = $dir . '/' . $name;
			file_put_contents( $path, wp_remote_retrieve_body( $res ) ); // phpcs:ignore WordPress.WP.AlternativeFunctions
			return $path;
		}

		private static function fail( $entry_id, $report ) {
			self::alert( $entry_id, isset( $report['erreur'] ) ? $report['erreur'] : 'erreur inconnue', $report );
			return $report;
		}

		private static function alert( $entry_id, $message, $report = array() ) {
			if ( ! self::is_live() ) {
				return; // Pas d'alerte pendant les tests.
			}
			wp_mail(
				self::ALERT_EMAIL,
				'[agenda.flashfm.fr] Facture Pennylane à vérifier (commande ' . $entry_id . ')',
				"La facture Pennylane de la commande n° {$entry_id} n'a pas pu être finalisée automatiquement.\n\nMotif : {$message}\n\nÀ faire : créer ou vérifier la facture dans Pennylane.\n\nDétail technique :\n" . print_r( $report, true ) // phpcs:ignore WordPress.PHP.DevelopmentFunctions
			);
		}
	}

	FlashFM_Pennylane_Factures::init();
}
