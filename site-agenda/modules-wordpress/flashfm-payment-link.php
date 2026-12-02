<?php
/**
 * Flash FM - agenda.flashfm.fr
 * Liens de paiement préremplis et verrouillés.
 *
 * Deux parcours :
 * - agenda      : demande Bons Plans (formulaire 3) -> règlement (formulaire 4, page 40)
 * - partenariat : demande de partenariat (formulaire 5) -> règlement (formulaire 6, page 47)
 *
 * - Chaque demande reçoit un lien de paiement unique et signé (?ref=<id>-<signature>),
 *   ajouté aux e-mails internes via le code {flashfm_payment_link}.
 * - Sur la page de règlement, ce lien préremplit la demande, masque les champs connus
 *   et affiche un récapitulatif.
 * - À l'envoi, le serveur vérifie que la commande et la TVA correspondent à la demande.
 * - Le paiement est relié à la demande d'origine ; une demande réglée ne peut pas être payée deux fois.
 * - Sans paramètre ref, la page fonctionne comme avant (anciens liens), avec contrôle de la TVA.
 */
if ( ! defined( 'ABSPATH' ) ) {
	return;
}

if ( ! class_exists( 'FlashFM_Payment_Links' ) ) {

	final class FlashFM_Payment_Links {

		const META_PAYMENT_ENTRY = 'flashfm_payment_entry_id';
		const DIGITAL_PRICE_TTC  = 59;

		/** @var array Contexte par formulaire de paiement (false = pas de lien). */
		private static $ctx = array();

		public static function configs() {
			return array(
				'agenda'      => array(
					'key'            => 'agenda',
					'salt'           => 'flashfm-agenda',
					'request_form'   => 3,
					'payment_form'   => 4,
					'page'           => 40,
					'intro_marker'   => 'Règlement de votre communication',
					'choice_marker'  => 'Choisissez la formule de communication',
					'digital_marker' => 'Option visibilité digitale',
					'qty_field'      => 'item-quantity',
					'payment_fields' => array( 'payment_input_1', 'payment_input_2', 'payment_input_3' ),
					'recap_title'    => 'Votre demande validée',
				),
				'partenariat' => array(
					'key'            => 'partenariat',
					'salt'           => 'flashfm-partenariat',
					'request_form'   => 5,
					'payment_form'   => 6,
					'page'           => 47,
					'intro_marker'   => 'Règlement de votre partenariat',
					'choice_marker'  => 'Choisissez la formule Partenaire',
					'digital_marker' => '',
					'qty_field'      => '',
					'payment_fields' => array( 'payment_input_1' ),
					'recap_title'    => 'Votre partenariat validé',
				),
			);
		}

		private static function cfg_by( $field, $form_id ) {
			foreach ( self::configs() as $cfg ) {
				if ( (int) $cfg[ $field ] === (int) $form_id ) {
					return $cfg;
				}
			}
			return null;
		}

		public static function init() {
			add_filter( 'fluentform/shortcode_parser_callback_flashfm_payment_link', array( __CLASS__, 'smartcode' ), 10, 2 );
			add_action( 'fluentform/before_form_render', array( __CLASS__, 'before_render' ), 5, 1 );
			foreach ( array( 'input_text', 'input_date', 'input_name', 'input_email', 'multi_payment_component', 'item_quantity_component', 'custom_html', 'input_hidden' ) as $el ) {
				add_filter( 'fluentform/rendering_field_data_' . $el, array( __CLASS__, 'prefill' ), 20, 2 );
			}
			add_filter( 'fluentform/validation_errors', array( __CLASS__, 'validate' ), 20, 4 );
			add_action( 'fluentform/submission_inserted', array( __CLASS__, 'link_payment' ), 20, 3 );
			add_action( 'wp_head', array( __CLASS__, 'css' ) );
		}

		/* ---------- Référence signée ---------- */

		public static function token( $cfg, $entry_id ) {
			return substr( hash_hmac( 'sha256', $cfg['salt'] . '|' . (int) $entry_id, wp_salt( 'auth' ) ), 0, 16 );
		}

		public static function ref( $cfg, $entry_id ) {
			return (int) $entry_id . '-' . self::token( $cfg, $entry_id );
		}

		public static function url( $cfg, $entry_id ) {
			return add_query_arg( 'ref', self::ref( $cfg, $entry_id ), get_permalink( $cfg['page'] ) );
		}

		/** Demande correspondant à une référence valide pour ce parcours, sinon null. */
		public static function entry_from_ref( $cfg, $ref ) {
			if ( ! is_string( $ref ) || ! preg_match( '/^(\d+)-([a-f0-9]{16})$/', trim( $ref ), $m ) ) {
				return null;
			}
			if ( ! hash_equals( self::token( $cfg, $m[1] ), $m[2] ) ) {
				return null;
			}
			$row = wpFluent()->table( 'fluentform_submissions' )
				->where( 'id', (int) $m[1] )
				->where( 'form_id', $cfg['request_form'] )
				->first();
			if ( ! $row ) {
				return null;
			}
			$data = json_decode( $row->response, true );
			return is_array( $data ) ? array( 'id' => (int) $row->id, 'data' => $data ) : null;
		}

		/** Commande attendue, déduite de la demande. */
		public static function order( $cfg, $data ) {
			$formula = isset( $data['input_radio'] ) ? (string) $data['input_radio'] : '';
			$unit    = preg_match( '/(\d+(?:[.,]\d+)?)\s*€/u', $formula, $m ) ? (float) str_replace( ',', '.', $m[1] ) : 0;
			$depts   = array();
			$qty     = 1;
			$digital = '';
			if ( 'agenda' === $cfg['key'] ) {
				$depts = array_values( array_filter( array_map( 'strval', (array) ( isset( $data['checkbox'] ) ? $data['checkbox'] : array() ) ) ) );
				$qty   = count( $depts );
				// Une seule case « option réseaux sociaux » depuis le 24/11/2026 (champ digital) ;
				// les anciennes demandes peuvent encore contenir digital_2 (abonnements).
				// Sur la page de paiement : payment_input_2 = option formule 1 semaine,
				// payment_input_3 = option « 1re manifestation » des formules 6 mois et 1 an.
				$is_week = false !== strpos( (string) ( isset( $data['input_radio'] ) ? $data['input_radio'] : '' ), '1 semaine' );
				if ( ! empty( $data['digital_2'] ) ) {
					$digital = 'payment_input_3';
				} elseif ( ! empty( $data['digital'] ) ) {
					$digital = $is_week ? 'payment_input_2' : 'payment_input_3';
				}
			}
			return array(
				'formula' => $formula,
				'depts'   => $depts,
				'qty'     => $qty,
				'digital' => $digital,
				'total'   => $unit * $qty + ( $digital ? self::DIGITAL_PRICE_TTC : 0 ),
			);
		}

		/** Entrée de paiement réglée liée à une demande, sinon null. */
		public static function paid_entry( $request_id ) {
			$metas = wpFluent()->table( 'fluentform_submission_meta' )
				->where( 'response_id', (int) $request_id )
				->where( 'meta_key', self::META_PAYMENT_ENTRY )
				->get();
			foreach ( $metas as $meta ) {
				$p = wpFluent()->table( 'fluentform_submissions' )->where( 'id', (int) $meta->value )->first();
				if ( $p && 'paid' === $p->payment_status ) {
					return $p;
				}
			}
			return null;
		}

		/* ---------- E-mails : {flashfm_payment_link} ---------- */

		public static function smartcode( $value, $parser ) {
			$form  = $parser::getForm();
			$entry = $parser::getEntry();
			$cfg   = $form ? self::cfg_by( 'request_form', $form->id ) : null;
			if ( ! $cfg || ! $entry ) {
				return '';
			}
			return esc_url( self::url( $cfg, $entry->id ) );
		}

		/* ---------- Page de règlement ---------- */

		private static function ctx( $form ) {
			if ( ! $form || is_admin() ) {
				return null;
			}
			$cfg = self::cfg_by( 'payment_form', $form->id );
			if ( ! $cfg ) {
				return null;
			}
			$key = (int) $form->id;
			if ( array_key_exists( $key, self::$ctx ) ) {
				return self::$ctx[ $key ] ? self::$ctx[ $key ] : null;
			}
			self::$ctx[ $key ] = false;
			$ref               = isset( $_GET['ref'] ) ? sanitize_text_field( wp_unslash( $_GET['ref'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification
			if ( '' === $ref ) {
				return null;
			}
			$entry = self::entry_from_ref( $cfg, $ref );
			if ( ! $entry ) {
				self::$ctx[ $key ] = array( 'cfg' => $cfg, 'invalid' => true );
				return self::$ctx[ $key ];
			}
			self::$ctx[ $key ] = array(
				'cfg'     => $cfg,
				'invalid' => false,
				'ref'     => $ref,
				'entry'   => $entry,
				'order'   => self::order( $cfg, $entry['data'] ),
				'paid'    => (bool) self::paid_entry( $entry['id'] ),
			);
			return self::$ctx[ $key ];
		}

		public static function before_render( $form ) {
			$c = self::ctx( $form );
			if ( ! $c ) {
				return;
			}
			$msg = '';
			if ( ! empty( $c['invalid'] ) ) {
				$msg = 'Ce lien de paiement n\'est pas valide. Vérifiez qu\'il a été copié en entier, ou contactez-nous au 05 55 31 00 00.';
			} elseif ( $c['paid'] ) {
				$msg = 'Cette demande a déjà été réglée. Merci ! Pour toute question, contactez-nous au 05 55 31 00 00.';
			}
			if ( $msg ) {
				echo '<div class="flashfm-notice">' . esc_html( $msg ) . '</div><style>.fluentform_wrapper_' . (int) $form->id . '{display:none!important}</style>';
			}
		}

		public static function prefill( $data, $form ) {
			$c = self::ctx( $form );
			if ( ! $c || ! empty( $c['invalid'] ) || $c['paid'] ) {
				return $data;
			}
			$cfg  = $c['cfg'];
			$d    = $c['entry']['data'];
			$o    = $c['order'];
			$name = isset( $data['attributes']['name'] ) ? $data['attributes']['name'] : '';
			$lock = false;

			switch ( $data['element'] ) {
				case 'input_text':
					if ( in_array( $name, array( 'input_text', 'input_text_1' ), true ) ) {
						$data['attributes']['value'] = isset( $d[ $name ] ) ? (string) $d[ $name ] : '';
						$lock                        = true;
					}
					break;
				case 'input_date':
					if ( 'datetime_1' === $name ) {
						$data['attributes']['value'] = isset( $d['datetime'] ) ? (string) $d['datetime'] : '';
						$lock                        = true;
					}
					break;
				case 'input_name':
					foreach ( array( 'first_name', 'last_name' ) as $k ) {
						if ( isset( $data['fields'][ $k ] ) && ! empty( $d['names'][ $k ] ) ) {
							$data['fields'][ $k ]['attributes']['value'] = (string) $d['names'][ $k ];
						}
					}
					break;
				case 'input_email':
					if ( ! empty( $d['email'] ) ) {
						$data['attributes']['value'] = sanitize_email( $d['email'] );
					}
					break;
				case 'multi_payment_component':
					// Fluent Forms coche l'option dont le PRIX correspond à la valeur par défaut.
					$options = isset( $data['settings']['pricing_options'] ) ? (array) $data['settings']['pricing_options'] : array();
					if ( 'payment_input_1' === $name ) {
						foreach ( $options as $opt ) {
							if ( isset( $opt['label'], $opt['value'] ) && $opt['label'] === $o['formula'] ) {
								$data['attributes']['value'] = (string) $opt['value'];
								$lock                        = true;
							}
						}
					} elseif ( $o['digital'] && $name === $o['digital'] && isset( $options[0]['value'] ) ) {
						$data['attributes']['value'] = array( (string) $options[0]['value'] );
						$lock                        = true;
					}
					break;
				case 'item_quantity_component':
					if ( $cfg['qty_field'] && $name === $cfg['qty_field'] ) {
						$data['attributes']['value']    = (string) $o['qty'];
						$data['attributes']['readonly'] = 'readonly';
						$lock                           = true;
					}
					break;
				case 'custom_html':
					$html = isset( $data['settings']['html_codes'] ) ? $data['settings']['html_codes'] : '';
					if ( false !== strpos( $html, $cfg['choice_marker'] ) ) {
						$lock = true;
					} elseif ( false !== strpos( $html, $cfg['intro_marker'] ) ) {
						$data['settings']['html_codes'] = $html . self::recap_html( $c );
					} elseif ( $o['digital'] && $cfg['digital_marker'] && false !== strpos( $html, $cfg['digital_marker'] ) ) {
						$lock = true; // Option déjà choisie : présentation inutile.
					}
					break;
				case 'input_hidden':
					if ( 'flashfm_ref' === $name ) {
						$data['attributes']['value'] = $c['ref'];
					}
					break;
			}

			if ( $lock ) {
				$current                             = isset( $data['settings']['container_class'] ) ? $data['settings']['container_class'] : '';
				$data['settings']['container_class'] = trim( $current . ' flashfm-locked' );
				if ( in_array( $data['element'], array( 'input_text', 'input_date' ), true ) ) {
					$data['attributes']['readonly'] = 'readonly';
				}
			}
			return $data;
		}

		private static function recap_html( $c ) {
			$cfg  = $c['cfg'];
			$d    = $c['entry']['data'];
			$o    = $c['order'];
			$rows = array(
				'Association'   => isset( $d['input_text'] ) ? $d['input_text'] : '',
				'Manifestation' => isset( $d['input_text_1'] ) ? $d['input_text_1'] : '',
				'Date'          => trim( ( isset( $d['datetime'] ) ? $d['datetime'] : '' ) . ( ! empty( $d['datetime_1'] ) ? ' au ' . $d['datetime_1'] : '' ) ),
				'Formule'       => $o['formula'],
			);
			if ( 'agenda' === $cfg['key'] ) {
				$rows['Départements']           = implode( ', ', $o['depts'] ) . ' (' . $o['qty'] . ')';
				$rows['Option réseaux sociaux'] = $o['digital'] ? 'Oui (+' . self::DIGITAL_PRICE_TTC . ' € TTC)' : 'Non';
			}
			$h = '<div class="flashfm-recap"><p class="flashfm-recap__title">' . esc_html( $cfg['recap_title'] ) . '</p><dl>';
			foreach ( $rows as $label => $value ) {
				$h .= '<dt>' . esc_html( $label ) . '</dt><dd>' . esc_html( $value ) . '</dd>';
			}
			$h .= '<dt>Total TTC</dt><dd class="flashfm-recap__total">' . esc_html( number_format_i18n( $o['total'], 2 ) ) . ' €</dd>';
			$h .= '</dl><p class="flashfm-recap__note">Il vous reste à compléter l\'adresse de facturation et à régler par carte bancaire.</p></div>';
			return $h;
		}

		public static function css() {
			$pages = array_map(
				function ( $cfg ) {
					return $cfg['page'];
				},
				array_values( self::configs() )
			);
			if ( ! is_page( $pages ) ) {
				return;
			}
			echo '<style id="flashfm-payment-link">'
				. '.flashfm-locked{display:none!important}'
				. '.flashfm-recap{margin:1.25em 0;padding:1em 1.25em;border:2px solid #9a2bb0;border-radius:8px;background:#fff}'
				. '.flashfm-recap__title{margin:0 0 .6em;font-weight:700;color:#9a2bb0;font-size:1.1em}'
				. '.flashfm-recap dl{display:grid;grid-template-columns:max-content 1fr;gap:.35em 1em;margin:0}'
				. '.flashfm-recap dt{font-weight:600;color:#4a5568}.flashfm-recap dd{margin:0}'
				. '.flashfm-recap__total{font-weight:700;font-size:1.15em;color:#9a2bb0}'
				. '.flashfm-recap__note{margin:.8em 0 0;font-size:.95em;color:#4a5568}'
				. '.flashfm-notice{margin:1.5em 0;padding:1em 1.25em;border-left:4px solid #9a2bb0;background:#fff;font-weight:600}'
				. '@media (max-width:480px){.flashfm-recap dl{grid-template-columns:1fr}.flashfm-recap dd{margin-bottom:.4em}}'
				. '</style>';
		}

		/* ---------- Contrôle serveur à l'envoi ---------- */

		/** Prix HT par champ de paiement et par libellé, lus dans le formulaire. */
		private static function prices( $form ) {
			$fields = json_decode( $form->form_fields, true );
			$prices = array();
			$walk   = function ( $list ) use ( &$walk, &$prices ) {
				foreach ( (array) $list as $f ) {
					if ( isset( $f['element'] ) && 'container' === $f['element'] ) {
						foreach ( (array) $f['columns'] as $col ) {
							$walk( isset( $col['fields'] ) ? $col['fields'] : array() );
						}
					} elseif ( isset( $f['element'] ) && 'multi_payment_component' === $f['element'] ) {
						foreach ( (array) $f['settings']['pricing_options'] as $opt ) {
							$prices[ $f['attributes']['name'] ][ $opt['label'] ] = (float) $opt['value'];
						}
					}
				}
			};
			$walk( isset( $fields['fields'] ) ? $fields['fields'] : array() );
			return $prices;
		}

		/** TVA attendue : TTC arrondi à l'euro moins HT (même calcul que le formulaire). */
		public static function expected_vat( $cfg, $form, $formData ) {
			$prices = self::prices( $form );
			$vat    = 0.0;
			foreach ( $cfg['payment_fields'] as $name ) {
				if ( empty( $formData[ $name ] ) ) {
					continue;
				}
				$qty = 1;
				if ( 'payment_input_1' === $name && $cfg['qty_field'] ) {
					$qty = max( 0, (int) ( isset( $formData[ $cfg['qty_field'] ] ) ? $formData[ $cfg['qty_field'] ] : 0 ) );
				}
				foreach ( (array) $formData[ $name ] as $label ) {
					if ( isset( $prices[ $name ][ $label ] ) ) {
						$ht   = $prices[ $name ][ $label ];
						$vat += ( round( $ht * 1.2 ) - $ht ) * $qty;
					}
				}
			}
			return round( $vat, 2 );
		}

		public static function validate( $errors, $formData, $form, $fields ) {
			$cfg = $form ? self::cfg_by( 'payment_form', $form->id ) : null;
			if ( ! $cfg ) {
				return $errors;
			}
			$fail = function ( $message ) use ( &$errors ) {
				$errors['flashfm_payment'] = array( $message );
				return $errors;
			};

			// TVA : vérifiée pour tous les paiements, avec ou sans lien.
			$sent_vat = isset( $formData['custom-payment-amount'] ) ? (float) $formData['custom-payment-amount'] : 0.0;
			if ( ! empty( $formData['payment_input_1'] ) && abs( $sent_vat - self::expected_vat( $cfg, $form, $formData ) ) > 0.011 ) {
				return $fail( 'Le montant de la TVA est incorrect. Merci de recharger la page et de recommencer.' );
			}

			$ref = isset( $formData['flashfm_ref'] ) ? trim( (string) $formData['flashfm_ref'] ) : '';
			if ( '' === $ref ) {
				return $errors; // Ancien lien sans référence : comportement inchangé.
			}
			$entry = self::entry_from_ref( $cfg, $ref );
			if ( ! $entry ) {
				return $fail( 'Ce lien de paiement n\'est pas valide. Merci de nous contacter au 05 55 31 00 00.' );
			}
			if ( self::paid_entry( $entry['id'] ) ) {
				return $fail( 'Cette demande a déjà été réglée.' );
			}
			$o  = self::order( $cfg, $entry['data'] );
			$ok = isset( $formData['payment_input_1'] ) && (string) $formData['payment_input_1'] === $o['formula'];
			if ( $cfg['qty_field'] ) {
				$ok = $ok && (int) ( isset( $formData[ $cfg['qty_field'] ] ) ? $formData[ $cfg['qty_field'] ] : 0 ) === $o['qty'];
			}
			if ( $o['digital'] && empty( $formData[ $o['digital'] ] ) ) {
				$ok = false; // L'option choisie dans la demande ne peut pas être retirée (elle peut être ajoutée).
			}
			if ( ! $ok ) {
				return $fail( 'Le paiement ne correspond pas à votre demande. Merci de rouvrir le lien reçu par e-mail.' );
			}
			return $errors;
		}

		/** Relie le paiement à la demande d'origine. */
		public static function link_payment( $insert_id, $formData, $form ) {
			$cfg = $form ? self::cfg_by( 'payment_form', $form->id ) : null;
			if ( ! $cfg || empty( $formData['flashfm_ref'] ) ) {
				return;
			}
			$entry = self::entry_from_ref( $cfg, (string) $formData['flashfm_ref'] );
			if ( ! $entry ) {
				return;
			}
			$now = current_time( 'mysql' );
			wpFluent()->table( 'fluentform_submission_meta' )->insert(
				array(
					'response_id' => $entry['id'],
					'form_id'     => $cfg['request_form'],
					'meta_key'    => self::META_PAYMENT_ENTRY,
					'value'       => (string) (int) $insert_id,
					'created_at'  => $now,
					'updated_at'  => $now,
				)
			);
		}
	}

	FlashFM_Payment_Links::init();
}
