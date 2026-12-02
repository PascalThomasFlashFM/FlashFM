/*
 * Flash FM - export des contacts associations (lecture seule).
 * À exécuter sur agenda.flashfm.fr via Novamira (voir ../README.md).
 *
 * Sources :
 *   - FluentCRM (fc_subscribers) : contacts alimentés par le formulaire agenda ;
 *   - formulaires Fluent Forms : 3 (demande Bons Plans), 4 (paiement Bons Plans),
 *     5 (demande de partenariat), 6 (paiement partenariat).
 * Une ligne par adresse e-mail, avec le type de relation (agenda, partenariat, ou les deux),
 * les dates de première et de dernière demande, et l'état d'abonnement FluentCRM.
 * Les contacts désabonnés ou en erreur dans FluentCRM sont signalés (colonne crm_statut)
 * pour être exclus des envois.
 */
global $wpdb;
$p = $wpdb->prefix;
$c = array();

foreach ( $wpdb->get_results( "SELECT email, first_name, last_name, status FROM {$p}fc_subscribers", ARRAY_A ) as $s ) {
	$e = strtolower( trim( $s['email'] ) );
	if ( ! is_email( $e ) ) {
		continue;
	}
	$c[ $e ] = array(
		'email'       => $e,
		'prenom'      => trim( (string) $s['first_name'] ),
		'nom'         => trim( (string) $s['last_name'] ),
		'association' => '',
		'types'       => array(),
		'premiere'    => '',
		'derniere'    => '',
		'crm_statut'  => (string) $s['status'],
	);
}

$type = array( 3 => 'agenda', 4 => 'agenda', 5 => 'partenariat', 6 => 'partenariat' );
$rows = $wpdb->get_results( "SELECT form_id, response, created_at FROM {$p}fluentform_submissions WHERE form_id IN (3,4,5,6) AND status <> 'trashed' ORDER BY created_at ASC", ARRAY_A );
foreach ( $rows as $r ) {
	$d = json_decode( $r['response'], true );
	if ( empty( $d['email'] ) ) {
		continue;
	}
	$e = strtolower( trim( $d['email'] ) );
	if ( ! is_email( $e ) || false !== strpos( (string) ( isset( $d['input_text'] ) ? $d['input_text'] : '' ), 'TEST - ' ) ) {
		continue;
	}
	if ( ! isset( $c[ $e ] ) ) {
		$c[ $e ] = array( 'email' => $e, 'prenom' => '', 'nom' => '', 'association' => '', 'types' => array(), 'premiere' => '', 'derniere' => '', 'crm_statut' => 'absent' );
	}
	$n = isset( $d['names'] ) ? $d['names'] : ( isset( $d['names_1'] ) ? $d['names_1'] : array() );
	if ( '' === $c[ $e ]['prenom'] && ! empty( $n['first_name'] ) ) {
		$c[ $e ]['prenom'] = trim( $n['first_name'] );
	}
	if ( '' === $c[ $e ]['nom'] && ! empty( $n['last_name'] ) ) {
		$c[ $e ]['nom'] = trim( $n['last_name'] );
	}
	if ( ! empty( $d['input_text'] ) ) {
		$c[ $e ]['association'] = trim( $d['input_text'] ); // La plus récente l'emporte.
	}
	$c[ $e ]['types'][ $type[ (int) $r['form_id'] ] ] = 1;
	$day = substr( $r['created_at'], 0, 10 );
	if ( '' === $c[ $e ]['premiere'] ) {
		$c[ $e ]['premiere'] = $day;
	}
	$c[ $e ]['derniere'] = $day;
}

foreach ( $c as &$x ) {
	$t = array_keys( $x['types'] );
	sort( $t );
	$x['types'] = $t ? implode( '+', $t ) : 'agenda'; // Contact FluentCRM sans demande retrouvée : liste Agenda.
}
unset( $x );
return array_values( $c );
