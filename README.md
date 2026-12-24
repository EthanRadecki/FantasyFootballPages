# Preach analysis data

Exported 2026-12-24T19:06:41+00:00.

Load any table with pandas.read_csv('<kind>/<table>.csv.gz'). Column types are in manifest.json.

| table | rows | columns |
| --- | --- | --- |
| canonical/adp | 2918 | season, source, rank, player_name, pro_team, position, adp, player_id |
| canonical/draft_picks | 1584 | season, overall_pick, round, round_pick, team_id, player_id, keeper, bid_amount, manager_key, espn_overall_pick, espn_round_pick, espn_manager_key, draft_slot |
| canonical/future_matchups | 0 | season, week, matchup_period, game_id, team_id, opponent_team_id, manager_key, opponent_manager_key |
| canonical/lineups | 27319 | season, week, team_id, player_id, player_name, position, slot, started, points, manager_key |
| canonical/managers | 16 | manager_key, espn_name |
| canonical/matchups | 1669 | season, week, matchup_period, game_id, team_id, opponent_team_id, points, opponent_points, result, score_tied, tier, is_bye, is_playoff_week, period_weeks, first_week, points_total, opponent_points_total, manager_key, opponent_manager_key |
| canonical/player_seasons | 2612 | season, player_id, player_name, position |
| canonical/player_stats | 7739 | season, player_id, player_name, position, pro_team_id, pool_status, on_team_id, percent_owned, pool_rank, total_points, avg_points, games |
| canonical/players | 862 | player_id, player_name, position |
| canonical/pro_games | 544 | season, week, pro_team_id, opponent_pro_team_id, home |
| canonical/pro_teams | 33 | season, pro_team_id, abbrev, bye_week |
| canonical/projections | 1060 | season, week, source, team_id, player_id, player_name, position, pro_team_id, slot, pool_status, percent_owned, projected_points, manager_key |
| canonical/seasons | 7 | season, team_count, regular_season_periods, playoff_team_count, final_scoring_period, faab_enabled, faab_budget, is_active |
| canonical/teams | 99 | season, team_id, manager_key, co_owner_keys, team_name, abbrev, logo_url, final_rank, playoff_seed, division_id, division_name |
| canonical/transactions | 20585 | season, scoring_period, transaction_id, item_index, type, status, item_type, player_id, from_team_id, to_team_id, team_id, bid_amount, proposed_at_ms, related_transaction_id, source, manager_key |
| analysis/attribution_coefficients | 5 | factor, coef, std_coef, p_value |
| analysis/attribution_factors | 85 | season, manager_key, win_pct, draft_value, waiver_value, lineup_value, trade_value, schedule_luck, hidden |
| analysis/attribution_fit | 1 | n, r2, adj_r2, intercept, league_intercept, all_significant |
| analysis/attribution_managers | 16 | manager_key, seasons, win_pct, draft, waiver, lineup, trade, luck, predicted, residual, hidden |
| analysis/best_weeks | 10597 | manager_key, player_id, player_name, position, season, week, points |
| analysis/box_scores | 23856 | season, week, team_id, player_id, player_name, position, slot, started, points, manager_key, role, order |
| analysis/conference_managers | 16 | manager_key, wins, losses, ties, games, win_pct, conference, pf_per_game, pa_per_game, margin, hidden |
| analysis/conference_seasons | 14 | season, conference, wins, losses, ties, games, win_pct |
| analysis/conference_summary | 2 | conference, titles, title_games, playoff_trips, wins_regular, wins_playoff, pf_per_game |
| analysis/draft_archetype_matches | 42 | season, manager_key, cluster, dist_to_nearest, margin_over_2nd, rank, comp_season, comp_manager_key, comp_cluster, comp_dist |
| analysis/draft_archetype_stats | 1 | k, n_observations, n_managers, n_multi_cluster, win_pct_p, ppg_p, silhouette_pca, silhouette_raw, pca_components, pca_variance, silhouette_k3_gmm, bootstrap_mean_ari, bootstrap_std_ari, bootstrap_p5, bootstrap_p95, fill_notes |
| analysis/draft_archetypes | 4 | cluster, n, center_early_rb_pct, center_early_wr_pct, center_rb_wr_balance, center_positional_diversity, center_same_position_run_rate, center_draft_conviction, center_qb_patience, center_te_patience, center_k_patience, center_dst_patience, win_pct, ppg, surplus |
| analysis/draft_baselines | 28 | season, position, baseline |
| analysis/draft_board | 1584 | season, round, overall_pick, draft_slot, manager_key, player_id, player_name, position, ppg, games |
| analysis/draft_career_grades | 16 | manager_key, weighted_total, total_weight, total_picks, seasons, hidden, avg_surplus, rank |
| analysis/draft_fingerprint_career | 16 | manager_key, early_rb_pct, early_wr_pct, rb_wr_balance, positional_diversity, positional_concentration, same_position_run_rate, qb_patience, first_qb_pick, first_qb_round, first_qb_order, te_patience, first_te_pick, first_te_round, first_te_order, k_patience, first_k_pick, first_k_round, first_k_order, dst_patience, first_dst_pick, first_dst_round, first_dst_order, avg_adp_deviation, reach_tendency, value_hunting, draft_conviction, adp_independence, rb_adp_deviation, wr_adp_deviation, qb_adp_deviation, te_adp_deviation, k_adp_deviation, dst_adp_deviation, draft_adaptability, n_seasons, hidden |
| analysis/draft_fingerprint_seasons | 99 | season, manager_key, early_rb_pct, early_wr_pct, rb_wr_balance, positional_diversity, positional_concentration, same_position_run_rate, qb_patience, first_qb_pick, first_qb_round, first_qb_order, te_patience, first_te_pick, first_te_round, first_te_order, k_patience, first_k_pick, first_k_round, first_k_order, dst_patience, first_dst_pick, first_dst_round, first_dst_order, avg_adp_deviation, reach_tendency, value_hunting, draft_conviction, adp_independence, rb_adp_deviation, wr_adp_deviation, qb_adp_deviation, te_adp_deviation, k_adp_deviation, dst_adp_deviation, live, hidden |
| analysis/draft_heatmap | 978 | manager_key, round, draft_slot, avg_surplus, n_seasons, hidden |
| analysis/draft_hit_thresholds | 28 | season, position, cutoff, pos_avg |
| analysis/draft_hits | 1179 | season, overall_pick, round, round_pick, team_id, player_id, keeper, bid_amount, manager_key, espn_overall_pick, espn_round_pick, espn_manager_key, draft_slot, player_name, position, ppg, games, cutoff, pos_avg, hit, pts_above_avg, tier, hidden |
| analysis/draft_profile_career | 16 | manager_key, early_rb_pct, early_wr_pct, rb_wr_balance, positional_diversity, positional_concentration, same_position_run_rate, qb_patience, first_qb_pick, first_qb_round, first_qb_order, te_patience, first_te_pick, first_te_round, first_te_order, k_patience, first_k_pick, first_k_round, first_k_order, dst_patience, first_dst_pick, first_dst_round, first_dst_order, avg_adp_deviation, reach_tendency, value_hunting, draft_conviction, adp_independence, rb_adp_deviation, wr_adp_deviation, qb_adp_deviation, te_adp_deviation, k_adp_deviation, dst_adp_deviation, draft_adaptability, n_seasons, hidden, win_pct, ppg, surplus, norm_early_rb_pct, norm_early_wr_pct, norm_rb_wr_balance, norm_positional_diversity, norm_same_position_run_rate, norm_draft_conviction, norm_qb_patience, norm_te_patience, norm_k_patience, norm_dst_patience |
| analysis/draft_profile_seasons | 99 | season, manager_key, early_rb_pct, early_wr_pct, rb_wr_balance, positional_diversity, positional_concentration, same_position_run_rate, qb_patience, first_qb_pick, first_qb_round, first_qb_order, te_patience, first_te_pick, first_te_round, first_te_order, k_patience, first_k_pick, first_k_round, first_k_order, dst_patience, first_dst_pick, first_dst_round, first_dst_order, avg_adp_deviation, reach_tendency, value_hunting, draft_conviction, adp_independence, rb_adp_deviation, wr_adp_deviation, qb_adp_deviation, te_adp_deviation, k_adp_deviation, dst_adp_deviation, live, hidden, k_adp_deviation_filled, dst_adp_deviation_filled, win_pct, ppg, surplus, norm_early_rb_pct, norm_early_wr_pct, norm_rb_wr_balance, norm_positional_diversity, norm_same_position_run_rate, norm_draft_conviction, norm_qb_patience, norm_te_patience, norm_k_patience, norm_dst_patience, cluster |
| analysis/draft_season_grades | 99 | season, manager_key, draft_grade, total_weight, total_picks, picks_with_data, hidden, season_rank |
| analysis/draft_slot_managers | 99 | season, draft_slot, manager_key, is_live, hidden |
| analysis/draft_slot_results | 15 | draft_slot, seasons, playoff_rate, champion_rate, pf_per_game, dominance, expected_dominance, over_under |
| analysis/draft_starter_counts | 28 | season, position, starters, baseline_n, hit_n |
| analysis/draft_surplus | 1373 | season, overall_pick, round, round_pick, team_id, player_id, keeper, bid_amount, manager_key, espn_overall_pick, espn_round_pick, espn_manager_key, draft_slot, player_name, position, hidden, ppg, games, baseline, prv, expected_prv, n_comps, surplus, actual_prv, zeroed, live, weight, surplus_wtd |
| analysis/dst_flipped_games | 110 | manager_key, season, week, label, opponent, my_score, opp_score, my_adj, opp_adj, direction |
| analysis/dst_games | 726 | season, week, is_regular, manager_a, manager_b, score_a, score_b, pos_a, pos_b, adj_a, adj_b, actual_winner, adj_winner, flipped, label |
| analysis/dst_managers | 16 | manager_key, games, actual_w, actual_l, adj_w, adj_l, flipped, dst_ppg, hidden |
| analysis/dst_season_playoffs | 7 | season, actual_field, adj_field, gained, lost, playoff_flips, actual_champion, champion_changed, champion_eliminated_round |
| analysis/forfeited_weeks | 1 | season, week, manager_key |
| analysis/franchise_leaders | 3964 | manager_key, player_id, season, weeks_rostered, position, games_played, total_points, player_name |
| analysis/games | 726 | season, week, game_id, week_label, weeks, first_week, team_a_total, team_b_total, is_playoff, team_a_key, team_a_id, team_a_name, team_a_points, team_a_result, team_b_key, team_b_id, team_b_name, team_b_points, team_b_result, margin, combined |
| analysis/gauntlet_champions | 6 | season, manager_key, n, start_week, raw_pts, raw_dom, raw_streak, s_pts, s_dom, s_streak, gs, rank, total, hidden |
| analysis/gauntlet_window_games | 4004 | season, manager_key, n, start_week, week, week_label, opponent_key, own_score, opp_score, margin, opp_dom, opp_surge |
| analysis/gauntlet_windows | 1157 | season, manager_key, n, start_week, raw_pts, raw_dom, raw_streak, s_pts, s_dom, s_streak, gs, rank, total, hidden |
| analysis/head_to_head | 230 | manager_key, opponent_key, wins, losses, ties, games, win_pct, hidden |
| analysis/lineup_blunders | 10 | season, week, team_id, manager_key, opponent_manager_key, points, opponent_points, result, tier, is_playoff_week, actual_points, optimal_points, efficiency_gap, would_have_won, missed_win, forfeited, neglected, bench_depth, excluded |
| analysis/lineup_efficiency | 1452 | season, week, team_id, manager_key, opponent_manager_key, points, opponent_points, result, tier, is_playoff_week, actual_points, optimal_points, efficiency_gap, would_have_won, missed_win, forfeited, neglected, bench_depth, excluded |
| analysis/manager_seasons | 99 | season, manager_key, team_id, team_name, division_id, division_name, conference, wins, losses, ties, games, win_pct, points_for, points_against, pf_per_game, pa_per_game, point_diff_per_game, pf_rank, pa_rank, luck_rating, dominance, pa_z, final_rank, playoff_seed, made_playoffs, champion_appearance, champion, draft_slot, is_live, hidden |
| analysis/playoff_comps | 147 | season, manager_key, rank, comp_season, comp_manager_key, comp_team, comp_seed, comp_record, comp_ppg, similarity, outcome, deep, reasons, features |
| analysis/playoff_odds | 1357 | season, week, manager_key, odds, method, cutoff, hidden |
| analysis/playoff_pairs | 176 | season, higher_key, lower_key, higher_seed, lower_seed, higher_wins, lower_wins, meetings, seed_history, win_prob |
| analysis/playoff_profiles | 49 | season, manager_key, seed, hidden, team_name, wins, losses, ties, games, ppg, papg, ppg_rank, last3, ceiling, floor, sd, luck_w, all_play_w, all_play_l, star_share, drafted_share, top_pos, shares, top_players, path, resume, features, comp_rate, odds_semis, odds_final, odds_title, proj, odds_source, adjustments |
| analysis/position_acquisition | 102 | position, manager_key, drafted, waiver, traded, hidden |
| analysis/position_baseline | 702 | season, week, position, pos_mean, pos_std |
| analysis/position_career | 16 | manager_key, QB_avg, RB_avg, WR_avg, TE_avg, K_avg, D/ST_avg, QB_sd, RB_sd, WR_sd, TE_sd, K_sd, D/ST_sd, win_pct, hidden |
| analysis/position_coefficients | 6 | position, coef, std_coef, p_value, corr |
| analysis/position_consistency | 6 | position, avg_cv, sample |
| analysis/position_correlation | 6 | position, ppg_r, ppg_r2, ppg_slope, ppg_intercept, ppg_n, round_r, round_r2, round_slope, round_intercept, round_n |
| analysis/position_correlation_points | 594 | position, season, manager_key, win_pct, ppg, drafted_round, hidden |
| analysis/position_draft_capital | 672 | position, manager_key, season, round, career_avg_round, years_drafted, years_streamed, hidden |
| analysis/position_draft_order | 84 | position, order, ppg, weeks |
| analysis/position_draft_order_box | 84 | position, order, min, q1, median, q3, max, n |
| analysis/position_draft_vs_waiver | 50 | position, round, ppg, weeks, overall_drafted_ppg, overall_drafted_weeks, waiver_ppg, waiver_weeks, nth_pick |
| analysis/position_fit | 1 | n, r2 |
| analysis/position_flip_rates | 6 | position, flips, total, pct |
| analysis/position_net_impact | 96 | position, manager_key, gained, lost, net, hidden |
| analysis/position_season_flips | 42 | position, season, pct |
| analysis/projected_lineups | 126 | season, week, team_id, manager_key, slot, player_id, player_name, position, projected_points, source |
| analysis/projected_sos | 14 | season, manager_key, start_week, weeks_counted, own_avg_proj_ppg, sos_avg_opp_ppg, sos_rank, hidden |
| analysis/projected_team_weeks | 14 | season, week, manager_key, proj_points |
| analysis/quarterly_coefficients | 4 | quarter, weeks, coef, p_value, odds_ratio, corr |
| analysis/quarterly_fit | 1 | n, auc |
| analysis/rivalries | 115 | manager_key, opponent_key, wins, losses, ties, games, hidden |
| analysis/roster_stints | 4499 | manager_key, player_id, player_name, position, season, start, end, started, hidden |
| analysis/schedule_luck | 99 | season, manager_key, games, actual_wins, expected_wins, schedule_luck, hidden |
| analysis/schedule_swap | 1302 | season, manager_key, schedule_key, wins, losses, ties, games, pct, hidden |
| analysis/schedule_swap_summary | 99 | season, manager_key, wins, losses, ties, pct, avg_alt_pct, wins_gained, hidden |
| analysis/trade_explorer | 367 | group_id, season, scoring_period, multi, positions, manager_key, got, gave, trade_grade, realized_gains, fit_score, necessity_per_week, QUAD |
| analysis/trade_items | 928 | season, scoring_period, transaction_id, proposed_at_ms, player_id, from_manager_key, to_manager_key, player_name, position |
| analysis/trade_metrics | 367 | group_id, season, scoring_period, manager_key, num_transactions_in_group, num_managers_in_group, transaction_ids, gave_player_ids, got_player_ids, earliest_ts, trade_grade, realized_gains, necessity_raw, necessity_weeks, necessity_per_week, fit_score, low_stakes, z_trade_grade, z_realized_gains, z_fit_score, z_necessity, quad_raw, QUAD_unadjusted, QUAD |
| analysis/trade_reversals | 23 | season, original_transaction_id, reversal_transaction_id, original_at_ms, reversal_at_ms, reason |
| analysis/trade_sides | 367 | group_id, season, scoring_period, manager_key, num_transactions_in_group, num_managers_in_group, transaction_ids, gave_player_ids, got_player_ids, earliest_ts |
| analysis/trade_stints | 698 | group_id, season, scoring_period, manager_key, player_id, weeks_rostered, total_z, realized_z, position |
| analysis/waiver_best | 425 | season, manager_key, team_id, player_id, player_name, position, start_week, end_week, type, weeks_rostered, total_points, ppw, avg_z, total_z, hidden, scope, list_position, rank |
| analysis/waiver_leaderboard | 2017 | scope, position, type, manager_key, pickups, weeks, points, total_z, hidden, ppw, z_per_week |
| analysis/waiver_stints | 2086 | season, manager_key, team_id, player_id, player_name, position, start_week, end_week, type, weeks_rostered, total_points, ppw, avg_z, total_z, hidden |
| analysis/week_weights | 118 | season, week, week_weight |
