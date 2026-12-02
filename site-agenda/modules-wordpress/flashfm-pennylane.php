<?php
/**
 * Flash FM - agenda.flashfm.fr
 * Connexion à Pennylane (étape 1 : réglage de la clé et test de connexion).
 *
 * Réglages > Flash FM Pennylane
 * - La clé est saisie par l'administrateur, stockée côté serveur (option non chargée automatiquement)
 *   et jamais réaffichée : seuls ses 4 derniers caractères sont montrés.
 * - Le bouton « Tester la connexion » interroge Pennylane et affiche la société reliée.
 * Aucune facture n'est créée par ce module à ce stade.
 */
if ( ! defined( 'ABSPATH' ) ) {
	return;
}

if ( ! class_exists( 'FlashFM_Pennylane' ) ) {

	final class FlashFM_Pennylane {

		const OPTION_KEY  = 'flashfm_pennylane_api_key';
		const OPTION_TEST = 'flashfm_pennylane_last_test';
		const API_BASE    = 'https://app.pennylane.com/api/external/v2/';
		const PAGE        = 'flashfm-pennylane';

		public static function init() {
			add_action( 'admin_menu', array( __CLASS__, 'menu' ) );
			add_action( 'admin_post_flashfm_pennylane_save', array( __CLASS__, 'save' ) );
			add_action( 'admin_post_flashfm_pennylane_test', array( __CLASS__, 'test_action' ) );
		}

		public static function has_key() {
			return '' !== (string) get_option( self::OPTION_KEY, '' );
		}

		/** Appel à l'API Pennylane. Retourne [code HTTP, données décodées ou message]. */
		public static function request( $method, $path, $body = null ) {
			$key = (string) get_option( self::OPTION_KEY, '' );
			if ( '' === $key ) {
				return array( 0, 'Aucune clé enregistrée.' );
			}
			$args = array(
				'method'  => $method,
				'timeout' => 20,
				'headers' => array(
					'Authorization' => 'Bearer ' . $key,
					'Accept'        => 'application/json',
					'Content-Type'  => 'application/json',
				),
			);
			if ( null !== $body ) {
				$args['body'] = wp_json_encode( $body );
			}
			$res = wp_remote_request( self::API_BASE . ltrim( $path, '/' ), $args );
			if ( is_wp_error( $res ) ) {
				return array( 0, $res->get_error_message() );
			}
			$code = (int) wp_remote_retrieve_response_code( $res );
			$data = json_decode( wp_remote_retrieve_body( $res ), true );
			return array( $code, null !== $data ? $data : wp_remote_retrieve_body( $res ) );
		}

		/** Test de connexion : société reliée et accès en lecture aux trois ressources utiles. */
		public static function test() {
			$out = array( 'date' => current_time( 'mysql' ) );
			list( $code, $me ) = self::request( 'GET', 'me' );
			$out['me_code'] = $code;
			if ( 200 === $code && is_array( $me ) ) {
				$out['societe'] = isset( $me['company']['name'] ) ? $me['company']['name'] : '';
				$out['scopes']  = isset( $me['scopes'] ) ? $me['scopes'] : array();
			} else {
				$out['me_erreur'] = is_array( $me ) ? wp_json_encode( $me ) : (string) $me;
			}
			foreach ( array( 'customers', 'products', 'customer_invoices' ) as $res ) {
				list( $c ) = self::request( 'GET', $res . '?limit=1' );
				$out['acces'][ $res ] = $c;
			}
			$refused   = array_filter(
				$out['acces'],
				function ( $c ) {
					return 200 !== (int) $c;
				}
			);
			$out['ok'] = 200 === $out['me_code'] && ! $refused;
			update_option( self::OPTION_TEST, $out, false );
			return $out;
		}

		public static function menu() {
			add_options_page( 'Flash FM Pennylane', 'Flash FM Pennylane', 'manage_options', self::PAGE, array( __CLASS__, 'render' ) );
		}

		public static function save() {
			if ( ! current_user_can( 'manage_options' ) ) {
				wp_die( 'Accès refusé.' );
			}
			check_admin_referer( 'flashfm_pennylane_save' );
			$key = isset( $_POST['flashfm_pennylane_key'] ) ? trim( sanitize_text_field( wp_unslash( $_POST['flashfm_pennylane_key'] ) ) ) : '';
			if ( isset( $_POST['flashfm_pennylane_delete'] ) ) {
				delete_option( self::OPTION_KEY );
				delete_option( self::OPTION_TEST );
			} elseif ( '' !== $key ) {
				update_option( self::OPTION_KEY, $key, false );
				self::test();
			}
			wp_safe_redirect( admin_url( 'options-general.php?page=' . self::PAGE ) );
			exit;
		}

		public static function test_action() {
			if ( ! current_user_can( 'manage_options' ) ) {
				wp_die( 'Accès refusé.' );
			}
			check_admin_referer( 'flashfm_pennylane_test' );
			self::test();
			wp_safe_redirect( admin_url( 'options-general.php?page=' . self::PAGE ) );
			exit;
		}

		public static function render() {
			if ( ! current_user_can( 'manage_options' ) ) {
				return;
			}
			$key  = (string) get_option( self::OPTION_KEY, '' );
			$test = get_option( self::OPTION_TEST );
			echo '<div class="wrap"><h1>Flash FM : connexion Pennylane</h1>';
			echo '<p>Collez ici la clé d\'accès générée dans Pennylane (Paramètres, rubrique développeurs). Elle est enregistrée sur le serveur et ne sera plus jamais affichée.</p>';

			echo '<form method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '">';
			wp_nonce_field( 'flashfm_pennylane_save' );
			echo '<input type="hidden" name="action" value="flashfm_pennylane_save">';
			echo '<table class="form-table"><tr><th scope="row"><label for="flashfm_pennylane_key">Clé d\'accès Pennylane</label></th><td>';
			echo '<input type="password" id="flashfm_pennylane_key" name="flashfm_pennylane_key" class="regular-text" autocomplete="off" placeholder="' . ( $key ? esc_attr( 'Clé enregistrée : ••••' . substr( $key, -4 ) ) : 'Coller la clé ici' ) . '">';
			echo '<p class="description">' . ( $key ? 'Une clé est enregistrée (se termine par ' . esc_html( substr( $key, -4 ) ) . '). Pour la remplacer, collez la nouvelle clé.' : 'Aucune clé enregistrée.' ) . '</p>';
			echo '</td></tr></table>';
			submit_button( $key ? 'Remplacer la clé et tester' : 'Enregistrer la clé et tester', 'primary', 'submit', false );
			if ( $key ) {
				echo ' <button type="submit" name="flashfm_pennylane_delete" value="1" class="button button-link-delete" onclick="return confirm(\'Supprimer la clé ?\')">Supprimer la clé</button>';
			}
			echo '</form>';

			if ( $key ) {
				echo '<form method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '" style="margin-top:16px">';
				wp_nonce_field( 'flashfm_pennylane_test' );
				echo '<input type="hidden" name="action" value="flashfm_pennylane_test">';
				submit_button( 'Tester la connexion', 'secondary', 'submit', false );
				echo '</form>';
			}

			if ( is_array( $test ) ) {
				$ok = ! empty( $test['ok'] );
				echo '<div class="notice ' . ( $ok ? 'notice-success' : 'notice-error' ) . '" style="margin-top:20px"><p><strong>' . ( $ok ? 'Connexion réussie.' : 'Connexion incomplète.' ) . '</strong> Dernier test : ' . esc_html( $test['date'] ) . '</p>';
				if ( ! empty( $test['societe'] ) ) {
					echo '<p>Société reliée : <strong>' . esc_html( $test['societe'] ) . '</strong></p>';
				}
				$labels = array( 'customers' => 'Clients', 'products' => 'Produits', 'customer_invoices' => 'Factures clients' );
				echo '<ul style="list-style:disc;margin-left:20px">';
				foreach ( (array) ( isset( $test['acces'] ) ? $test['acces'] : array() ) as $res => $code ) {
					echo '<li>' . esc_html( $labels[ $res ] ) . ' : ' . ( 200 === (int) $code ? 'accès OK' : 'refusé (code ' . (int) $code . ')' ) . '</li>';
				}
				echo '</ul></div>';
			}
			echo '</div>';
		}
	}

	FlashFM_Pennylane::init();
}
