package com.crazymotives.utility;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

import com.crazymotives.CrazymotivesMod;
import net.minecraft.core.BlockPos;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerChunkCache;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.TicketType;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.Level;

/**
 * Owner and book-keeper of every chunk ticket the mod holds.
 *
 * <p>Design constraints that this class exists to satisfy:
 *
 * <ul>
 *   <li><b>No persistent leak.</b> {@link #SIGNAL_TOWER} deliberately does
 *       <em>not</em> carry {@link TicketType#FLAG_PERSIST}, so nothing is ever
 *       written to {@code level.dat}. A crash, a kill -9 or any missed release
 *       path is fully cleaned up by the next server start.</li>
 *   <li><b>No collision with {@code /forceload}.</b> The previous implementation
 *       called {@code ServerLevel#setChunkForced}, i.e. the world-global
 *       force-load flag. Placing a tower stole the player's own force-loaded
 *       chunks and breaking it deleted them. Tickets are a separate axis.</li>
 *   <li><b>Reference counting.</b> {@code TicketStorage#addTicket} de-duplicates
 *       tickets of the same type <em>and level</em>, so two towers with
 *       overlapping radii share one ticket. Releasing one tower must not drop a
 *       chunk another tower still needs, hence the per-chunk ref count here.</li>
 *   <li><b>Self healing.</b> {@link #audit(ServerLevel)} runs periodically and
 *       drops the tickets of any position that is no longer an active tower,
 *       whatever the reason (block replaced by another mod, world edit, a
 *       block entity that vanished without {@code setRemoved}).</li>
 * </ul>
 *
 * <p>Ticket level {@value #ENTITY_TICKING_RADIUS} is used as the
 * {@code addTicketWithRadius} radius: {@code ChunkLevel.byStatus(FULL) - 2 = 31}
 * which is exactly {@code ENTITY_TICKING_LEVEL}, i.e. the chunk really ticks
 * (mobs and minecarts move), it is not merely loaded.
 */
public final class SignalTowerTickets {

	/**
	 * Non-persistent, loading + simulating, keeps the dimension active.
	 * Same flags as vanilla's {@code FORCED} minus {@code FLAG_PERSIST}.
	 */
	public static final TicketType SIGNAL_TOWER = new TicketType(
			TicketType.NO_TIMEOUT,
			TicketType.FLAG_LOADING | TicketType.FLAG_SIMULATION | TicketType.FLAG_KEEP_DIMENSION_ACTIVE);

	/**
	 * {@code addTicketWithRadius(type, pos, r)} creates a ticket of level
	 * {@code 33 - r}. Entity ticking starts at level 31, so r = 2.
	 */
	private static final int ENTITY_TICKING_RADIUS = 2;

	/** How often {@link #audit(ServerLevel)} sweeps for orphaned tickets. */
	public static final int AUDIT_PERIOD_TICKS = 100;

	private static final Map<ResourceKey<Level>, LevelTickets> LEVELS = new HashMap<>();

	private SignalTowerTickets() {
	}

	/** Per-level book-keeping: which towers are active and how many want each chunk. */
	private static final class LevelTickets {
		/** tower position (packed) -> the chunks that tower is paying for. */
		final Map<Long, Set<ChunkPos>> towers = new HashMap<>();
		/** chunk -> number of towers currently holding it. */
		final Map<ChunkPos, Integer> refs = new HashMap<>();
	}

	private static LevelTickets stateFor(ServerLevel level) {
		return LEVELS.computeIfAbsent(level.dimension(), key -> new LevelTickets());
	}

	/** @return {@code true} if a tower at {@code towerPos} currently holds tickets. */
	public static boolean isActive(ServerLevel level, BlockPos towerPos) {
		LevelTickets state = LEVELS.get(level.dimension());
		return state != null && state.towers.containsKey(towerPos.asLong());
	}

	/** @return the number of chunks currently ticketed in this level (for tests / debug). */
	public static int ticketedChunkCount(ServerLevel level) {
		LevelTickets state = LEVELS.get(level.dimension());
		return state == null ? 0 : state.refs.size();
	}

	/** @return the number of towers currently holding tickets in this level. */
	public static int activeTowerCount(ServerLevel level) {
		LevelTickets state = LEVELS.get(level.dimension());
		return state == null ? 0 : state.towers.size();
	}

	/**
	 * Makes the {@code (2 * radius + 1)^2} chunk square around {@code towerPos}
	 * entity-ticking. Idempotent: calling it again for an already active tower
	 * does nothing, so it is safe to call from a per-tick method.
	 */
	public static void acquire(ServerLevel level, BlockPos towerPos, int radius) {
		LevelTickets state = stateFor(level);
		long key = towerPos.asLong();
		if (state.towers.containsKey(key)) {
			return;
		}

		ChunkPos center = ChunkPos.containing(towerPos);
		Set<ChunkPos> wanted = new HashSet<>();
		for (int dx = -radius; dx <= radius; dx++) {
			for (int dz = -radius; dz <= radius; dz++) {
				wanted.add(new ChunkPos(center.x() + dx, center.z() + dz));
			}
		}

		ServerChunkCache chunks = level.getChunkSource();
		state.towers.put(key, wanted);
		for (ChunkPos cp : wanted) {
			int before = state.refs.merge(cp, 1, Integer::sum);
			if (before == 1) {
				chunks.addTicketWithRadius(SIGNAL_TOWER, cp, ENTITY_TICKING_RADIUS);
			}
		}
		CrazymotivesMod.LOGGER.info("Signal tower {} acquired {} chunks in {}",
				towerPos, wanted.size(), level.dimension().identifier());
	}

	/** Drops this tower's claim; a chunk only loses its ticket when nobody else wants it. */
	public static void release(ServerLevel level, BlockPos towerPos) {
		LevelTickets state = LEVELS.get(level.dimension());
		if (state == null) {
			return;
		}
		Set<ChunkPos> wanted = state.towers.remove(towerPos.asLong());
		if (wanted == null) {
			return;
		}

		ServerChunkCache chunks = level.getChunkSource();
		for (ChunkPos cp : wanted) {
			Integer count = state.refs.get(cp);
			if (count == null) {
				continue;
			}
			if (count <= 1) {
				state.refs.remove(cp);
				chunks.removeTicketWithRadius(SIGNAL_TOWER, cp, ENTITY_TICKING_RADIUS);
			} else {
				state.refs.put(cp, count - 1);
			}
		}
		CrazymotivesMod.LOGGER.info("Signal tower {} released {} chunks in {}",
				towerPos, wanted.size(), level.dimension().identifier());
	}

	/** Releases every tower in a level (world unload / server stop). */
	public static void releaseAll(ServerLevel level) {
		LevelTickets state = LEVELS.remove(level.dimension());
		if (state == null || state.refs.isEmpty()) {
			return;
		}
		ServerChunkCache chunks = level.getChunkSource();
		for (ChunkPos cp : state.refs.keySet()) {
			chunks.removeTicketWithRadius(SIGNAL_TOWER, cp, ENTITY_TICKING_RADIUS);
		}
		CrazymotivesMod.LOGGER.info("Signal towers released {} chunk tickets in {} on shutdown",
				state.refs.size(), level.dimension().identifier());
		state.towers.clear();
		state.refs.clear();
	}

	/** Forgets all book-keeping without touching any level (server stopped). */
	public static void forgetEverything() {
		LEVELS.clear();
	}

	/**
	 * Sweeps for orphaned tickets: any position we are paying for that is no
	 * longer a powered signal tower is released. This is the safety net that
	 * makes a permanent leak impossible even if a release path is missed.
	 */
	public static void audit(ServerLevel level) {
		LevelTickets state = LEVELS.get(level.dimension());
		if (state == null || state.towers.isEmpty()) {
			return;
		}
		// Copy: release() mutates the map.
		java.util.List<Long> positions = new java.util.ArrayList<>(state.towers.keySet());
		for (long packed : positions) {
			BlockPos pos = BlockPos.of(packed);
			// Our own ticket keeps this chunk loaded, so the read is free and safe.
			if (!level.isLoaded(pos) || !SignalTowerBlock.isRunning(level.getBlockState(pos))) {
				CrazymotivesMod.LOGGER.info("Signal tower ticket audit: releasing orphaned tickets at {}", pos);
				release(level, pos);
			}
		}
	}
}
