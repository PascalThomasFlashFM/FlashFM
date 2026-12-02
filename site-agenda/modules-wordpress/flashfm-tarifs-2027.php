<?php
/**
 * Flash FM - agenda.flashfm.fr
 * Nouveaux tarifs Bons Plans Sorties au 1er janvier 2027 (heure de Paris).
 *
 * Règle : le tarif dépend de la DATE DE LA DEMANDE.
 * - Demande envoyée jusqu'au 31/12/2026 : ancien tarif (40 / 150 / 290 €), même si elle est payée en 2027.
 * - Demande envoyée à partir du 01/01/2027 : nouveau tarif (50 / 180 / 340 €).
 *
 * - Le formulaire de paiement (4) contient les deux grilles. Ce module n'affiche que la bonne :
 *   celle de la demande si le lien contient une référence, sinon celle de la date du jour.
 * - Au premier passage après le 01/01/2027 0 h, le module bascule une seule fois le formulaire
 *   de demande (3) et les textes de prix des pages agenda (11) et partenaires (45),
 *   garde une copie de l'ancien contenu et envoie un compte rendu par e-mail.
 */
if ( ! defined( 'ABSPATH' ) ) {
	return;
}

if ( ! class_exists( 'FlashFM_Tarifs_2027' ) ) {

	final class FlashFM_Tarifs_2027 {

		const STATUS_OPTION = 'flashfm_tarifs_2027_status';
		const LOCK_OPTION   = 'flashfm_tarifs_2027_lock';
		const BACKUP_OPTION = 'flashfm_tarifs_2027_backup';
		const REPORT_EMAIL  = 'agenda@flashfm.fr';

		/** @var int|null Date simulée, uniquement pour les tests lancés depuis PHP. */
		public static $now_override = null;

		public static function cutoff() {
			return ( new DateTimeImmutable( '2027-01-01 00:00:00', new DateTimeZone( 'Europe/Paris' ) ) )->getTimestamp();
		}

		public static function is_new( $ts = null ) {
			$now = null !== $ts ? $ts : ( null !== self::$now_override ? self::$now_override : time() );
			return $now >= self::cutoff();
		}

		/** Ancien libellé => [nouveau libellé, nouveau prix TTC]. */
		public static function map() {
			return array(
				'Formule 1 semaine : 40 €' => array( 'Formule 1 semaine : 50 €', 50 ),
				'Formule 6 mois : 150 €'   => array( 'Formule 6 mois : 180 €', 180 ),
				'Formule 1 an : 290 €'     => array( 'Formule 1 an : 340 €', 340 ),
			);
		}

		public static function init() {
			add_filter( 'fluentform/payment_field_multi_payment_component_pricing_options', array( __CLASS__, 'filter_options' ), 10, 3 );
			add_action( 'init', array( __CLASS__, 'maybe_switch' ), 20 );
		}

		/* ---------- Page de paiement : n'afficher que la bonne grille ---------- */

		public static function filter_options( $options, $data, $form ) {
			if ( ! $form || 4 !== (int) $form->id || ! isset( $data['attributes']['name'] ) ) {
				return $options;
			}
			$name = preg_replace( '/\[\]$/', '', $data['attributes']['name'] );
			if ( 'payment_input_1' !== $name || ! is_array( $options ) ) {
				return $options;
			}
			$old = array_keys( self::map() );
			$new = array_map(
				function ( $v ) {
					return $v[0];
				},
				array_values( self::map() )
			);

			// Lien avec référence : seule la formule de la demande (ancienne ou nouvelle grille).
			$ref = isset( $_GET['ref'] ) ? sanitize_text_field( wp_unslash( $_GET['ref'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification
			if ( '' !== $ref && class_exists( 'FlashFM_Payment_Links' ) ) {
				$cfgs  = FlashFM_Payment_Links::configs();
				$entry = FlashFM_Payment_Links::entry_from_ref( $cfgs['agenda'], $ref );
				if ( $entry ) {
					$formula = FlashFM_Payment_Links::order( $cfgs['agenda'], $entry['data'] )['formula'];
					$match   = array_values(
						array_filter(
							$options,
							function ( $o ) use ( $formula ) {
								return isset( $o['label'] ) && $o['label'] === $formula;
							}
						)
					);
					if ( $match ) {
						return $match;
					}
				}
			}

			// Sans référence : grille de la date du jour.
			$keep = self::is_new() ? $new : $old;
			$out  = array_values(
				array_filter(
					$options,
					function ( $o ) use ( $keep ) {
						return isset( $o['label'] ) && in_array( $o['label'], $keep, true );
					}
				)
			);
			return $out ? $out : $options;
		}

		/* ---------- Bascule du 1er janvier ---------- */

		public static function maybe_switch() {
			if ( ! self::is_new() || 'done' === get_option( self::STATUS_OPTION ) ) {
				return;
			}
			if ( ! add_option( self::LOCK_OPTION, time(), '', false ) ) {
				return; // Une autre requête s'en occupe.
			}
			$report = self::run( false );
			update_option( self::STATUS_OPTION, 'done', false );
			update_option( self::STATUS_OPTION . '_report', $report, false );
			wp_mail(
				self::REPORT_EMAIL,
				'[agenda.flashfm.fr] Nouveaux tarifs 2027 appliqués',
				"Bascule automatique des tarifs effectuée le " . wp_date( 'd/m/Y à H:i' ) . ".\n\n" . print_r( $report, true ) // phpcs:ignore WordPress.PHP.DevelopmentFunctions
			);
		}

		/**
		 * Applique (ou simule si $dry) la bascule. Retourne un compte rendu.
		 * Écritures directes en base pour ne pas passer par les filtres de nettoyage du contenu.
		 */
		public static function run( $dry = true ) {
			global $wpdb;
			$report = array();
			$backup = array();
			$map    = self::map();

			// 1) Formulaire de demande (3).
			$table = $wpdb->prefix . 'fluentform_forms';
			$raw   = $wpdb->get_var( "SELECT form_fields FROM $table WHERE id = 3" );
			$data  = json_decode( $raw );
			$count = array( 'options' => 0, 'conditions' => 0, 'html' => 0 );
			$swap  = function ( &$conds ) use ( $map, &$count ) {
				foreach ( (array) $conds as &$c ) {
					if ( isset( $c->field, $c->value ) && 'input_radio' === $c->field && isset( $map[ $c->value ] ) ) {
						$c->value = $map[ $c->value ][0];
						$count['conditions']++;
					}
				}
			};
			$walk  = function ( &$fields ) use ( &$walk, $map, &$count, $swap ) {
				foreach ( $fields as &$f ) {
					if ( 'container' === $f->element ) {
						foreach ( $f->columns as &$col ) {
							$walk( $col->fields );
						}
						continue;
					}
					if ( 'input_radio' === $f->element && 'input_radio' === $f->attributes->name ) {
						foreach ( $f->settings->advanced_options as &$o ) {
							if ( isset( $map[ $o->value ] ) ) {
								list( $label, $price ) = $map[ $o->value ];
								$o->value              = $label;
								$o->label              = $label . ' TTC par département';
								$o->calc_value         = (string) $price;
								$count['options']++;
							}
						}
					}
					if ( isset( $f->settings->conditional_logics->conditions ) ) {
						$swap( $f->settings->conditional_logics->conditions );
					}
					if ( 'custom_html' === $f->element && false !== strpos( $f->settings->html_codes, '= 80 € TTC' ) ) {
						$f->settings->html_codes = str_replace( '= 80 € TTC', '= 100 € TTC', $f->settings->html_codes );
						$count['html']++;
					}
				}
			};
			$walk( $data->fields );
			$report['formulaire_3'] = $count;
			$new_json               = wp_json_encode( $data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES );
			if ( 3 !== $count['options'] || ! $new_json || null === json_decode( $new_json ) ) {
				$report['formulaire_3']['erreur'] = 'non modifié (résultat inattendu)';
			} elseif ( ! $dry ) {
				$backup['form_3'] = $raw;
				$wpdb->update( $table, array( 'form_fields' => $new_json, 'updated_at' => current_time( 'mysql' ) ), array( 'id' => 3 ) );
			}

			// 2) Textes des pages. {nb} = espace insécable, quelle que soit son écriture
			// (caractère, &nbsp; ou &#160; selon l'éditeur) ; l'écriture trouvée est conservée.
			$pages = array(
				11 => array(
					'Dès 40{nb}€ TTC'       => 'Dès 50{nb}€ TTC',
					'>40{nb}€<'             => '>50{nb}€<',
					'>150{nb}€<'            => '>180{nb}€<',
					'>290{nb}€<'            => '>340{nb}€<',
					'revient à 80{nb}€ TTC' => 'revient à 100{nb}€ TTC',
				),
				45 => array(
					'dès 40{nb}€ TTC' => 'dès 50{nb}€ TTC',
				),
			);
			foreach ( $pages as $id => $pairs ) {
				$content = (string) $wpdb->get_var( $wpdb->prepare( "SELECT post_content FROM {$wpdb->posts} WHERE ID = %d", $id ) );
				$new     = $content;
				$found   = array();
				foreach ( $pairs as $from_tpl => $to_tpl ) {
					$n = 0;
					foreach ( array( "\xC2\xA0", '&nbsp;', '&#160;', ' ' ) as $nb ) {
						$from = str_replace( '{nb}', $nb, $from_tpl );
						$c    = substr_count( $new, $from );
						if ( $c ) {
							$n += $c;
							if ( 1 === $c ) {
								$new = str_replace( $from, str_replace( '{nb}', $nb, $to_tpl ), $new );
							}
						}
					}
					$found[ str_replace( '{nb}', ' ', $from_tpl ) ] = $n;
				}
				$report[ 'page_' . $id ] = $found;
				if ( ! $dry && $new !== $content ) {
					$backup[ 'page_' . $id ] = $content;
					$wpdb->update( $wpdb->posts, array( 'post_content' => $new ), array( 'ID' => $id ) );
					clean_post_cache( $id );
				}
			}

			if ( ! $dry ) {
				update_option( self::BACKUP_OPTION, $backup, false );
			}
			return $report;
		}
	}

	FlashFM_Tarifs_2027::init();
}
