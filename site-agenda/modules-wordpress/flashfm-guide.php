<?php
/**
 * Flash FM - agenda.flashfm.fr
 * Vente du « Guide complet de la communication, spécial associations ».
 *
 * - Le PDF est stocké hors du dossier public du site (option flashfm_guide_file).
 * - Après paiement (formulaire 8), l'acheteur reçoit un lien personnel et signé :
 *   https://agenda.flashfm.fr/?flashfm_guide=<id>-<signature>   (code e-mail : {flashfm_guide_link})
 * - Le fichier n'est envoyé que si la commande est réglée. Chaque téléchargement est compté.
 * - Le serveur vérifie le montant (32,50 € HT + 6,50 € de TVA = 39 € TTC).
 */
if ( ! defined( 'ABSPATH' ) ) {
	return;
}

if ( ! class_exists( 'FlashFM_Guide' ) ) {

	final class FlashFM_Guide {

		const FORM_ID       = 8;
		const PRICE_HT      = 32.50;
		const VAT           = 6.50;
		const SALT          = 'flashfm-guide';
		const DOWNLOAD_NAME = 'Guide-communication-associations-Flash-FM-2026.pdf';
		const META_COUNT    = 'flashfm_guide_downloads';

		public static function init() {
			add_filter( 'fluentform/shortcode_parser_callback_flashfm_guide_link', array( __CLASS__, 'smartcode' ), 10, 2 );
			add_filter( 'fluentform/validation_errors', array( __CLASS__, 'validate' ), 20, 4 );
			add_action( 'init', array( __CLASS__, 'maybe_download' ), 1 );
		}

		public static function token( $id ) {
			return substr( hash_hmac( 'sha256', self::SALT . '|' . $id, wp_salt( 'auth' ) ), 0, 20 );
		}

		public static function url( $entry_id ) {
			return add_query_arg( 'flashfm_guide', (int) $entry_id . '-' . self::token( (int) $entry_id ), home_url( '/' ) );
		}

		public static function smartcode( $value, $parser ) {
			$form  = $parser::getForm();
			$entry = $parser::getEntry();
			if ( ! $form || ! $entry || self::FORM_ID !== (int) $form->id ) {
				return '';
			}
			return esc_url( self::url( $entry->id ) );
		}

		/** Montant non modifiable côté navigateur. */
		public static function validate( $errors, $formData, $form, $fields ) {
			if ( ! $form || self::FORM_ID !== (int) $form->id ) {
				return $errors;
			}
			$item = isset( $formData['payment_input_1'] ) ? (float) $formData['payment_input_1'] : self::PRICE_HT;
			$vat  = isset( $formData['custom-payment-amount'] ) ? (float) $formData['custom-payment-amount'] : -1;
			if ( abs( $item - self::PRICE_HT ) > 0.001 || abs( $vat - self::VAT ) > 0.011 ) {
				$errors['flashfm_payment'] = array( 'Le montant est incorrect. Merci de recharger la page et de recommencer.' );
			}
			return $errors;
		}

		public static function maybe_download() {
			if ( empty( $_GET['flashfm_guide'] ) ) { // phpcs:ignore WordPress.Security.NonceVerification
				return;
			}
			$ref = sanitize_text_field( wp_unslash( $_GET['flashfm_guide'] ) ); // phpcs:ignore WordPress.Security.NonceVerification
			nocache_headers();
			header( 'X-Robots-Tag: noindex, nofollow', true );

			if ( ! preg_match( '/^(\d+)-([a-f0-9]{20})$/', $ref, $m ) || ! hash_equals( self::token( (int) $m[1] ), $m[2] ) ) {
				self::fail( 'Ce lien de téléchargement n\'est pas valide. Vérifiez qu\'il a été copié en entier, ou contactez-nous au 05 55 31 00 00.' );
			}
			$entry = wpFluent()->table( 'fluentform_submissions' )->where( 'id', (int) $m[1] )->where( 'form_id', self::FORM_ID )->first();
			if ( ! $entry || 'paid' !== $entry->payment_status ) {
				self::fail( 'Le paiement de cette commande n\'est pas encore confirmé. Réessayez dans quelques minutes ou contactez-nous au 05 55 31 00 00.' );
			}
			self::send_file( (int) $entry->id );
		}

		private static function send_file( $entry_id ) {
			$file = get_option( 'flashfm_guide_file' );
			if ( ! $file || ! is_readable( $file ) ) {
				self::fail( 'Le guide est momentanément indisponible. Contactez-nous au 05 55 31 00 00.' );
			}
			$count = (int) \FluentForm\App\Helpers\Helper::getSubmissionMeta( $entry_id, self::META_COUNT, 0 );
			\FluentForm\App\Helpers\Helper::setSubmissionMeta( $entry_id, self::META_COUNT, $count + 1, self::FORM_ID );

			while ( ob_get_level() ) {
				ob_end_clean();
			}
			header( 'Content-Type: application/pdf' );
			header( 'Content-Disposition: attachment; filename="' . self::DOWNLOAD_NAME . '"' );
			header( 'Content-Length: ' . filesize( $file ) );
			readfile( $file ); // phpcs:ignore WordPress.WP.AlternativeFunctions
			exit;
		}

		private static function fail( $message ) {
			wp_die( esc_html( $message ), 'Guide Flash FM', array( 'response' => 403 ) );
		}
	}

	FlashFM_Guide::init();
}
