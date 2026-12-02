<?php
/**
 * Flash FM - agenda.flashfm.fr
 * Pages de règlement (accessibles uniquement par le lien envoyé par mail) :
 * - retirées du menu automatique du thème
 * - exclues de Google (noindex) et du sitemap WordPress
 */
if ( ! defined( 'ABSPATH' ) ) {
	return;
}

if ( ! function_exists( 'flashfm_agenda_payment_page_ids' ) ) {
	function flashfm_agenda_payment_page_ids() {
		// 40 = Formulaire de règlement, 47 = Règlement Partenariat, 86 = Règlement communication digitale.
		return array( 40, 47, 86 );
	}
}

add_filter( 'wp_list_pages_excludes', function ( $exclude ) {
	return array_unique( array_merge( (array) $exclude, flashfm_agenda_payment_page_ids() ) );
} );

// Le menu automatique de Kadence passe une liste "include" qui ignore "exclude" : on retire les IDs de cette liste.
add_filter( 'wp_page_menu_args', function ( $args ) {
	if ( ! empty( $args['include'] ) ) {
		$ids             = array_map( 'intval', wp_parse_id_list( $args['include'] ) );
		$ids             = array_diff( $ids, flashfm_agenda_payment_page_ids() );
		$args['include'] = $ids ? implode( ',', $ids ) : '-1';
	}
	return $args;
} );

// Lecteurs audio (extraits des Bons Plans) : pas de bouton de téléchargement ni de clic droit "Enregistrer sous".
add_filter( 'render_block_core/audio', function ( $html ) {
	if ( false === strpos( $html, 'controlslist=' ) ) {
		$html = preg_replace( '/<audio\b/', '<audio controlslist="nodownload noplaybackrate" oncontextmenu="return false;"', $html, 1 );
	}
	return $html;
} );

// Documents PDF de paiement (Fluent PDF) : intitulé « FACTURE N° » au lieu de « Reçu : ».
add_filter( 'gettext', function ( $translation, $text, $domain ) {
	if ( 'fluentforms-pdf' === $domain && 'RECEIPT:' === $text ) {
		return 'FACTURE N°';
	}
	return $translation;
}, 10, 3 );

add_filter( 'wp_robots', function ( $robots ) {
	if ( is_page( flashfm_agenda_payment_page_ids() ) ) {
		$robots['noindex']  = true;
		$robots['nofollow'] = true;
	}
	return $robots;
} );

add_filter( 'wp_sitemaps_posts_query_args', function ( $args, $post_type ) {
	if ( 'page' === $post_type ) {
		$args['post__not_in'] = array_merge( isset( $args['post__not_in'] ) ? (array) $args['post__not_in'] : array(), flashfm_agenda_payment_page_ids() );
	}
	return $args;
}, 10, 2 );
