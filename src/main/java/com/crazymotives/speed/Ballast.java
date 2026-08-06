package com.crazymotives.speed;

import com.crazymotives.CrazymotivesMod;
import com.crazymotives.config.CrazymotivesConfig;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.tags.TagKey;
import net.minecraft.world.level.block.Block;

/**
 * "Ballast" is the bed a rail is laid on: blocks placed directly underneath a
 * rail make carts run faster on it.
 *
 * <table>
 *   <tr><th>Under the rail</th><th>Multiplier</th></tr>
 *   <tr><td>1 layer</td><td>{@code config.ballastOneLayerMultiplier} (2x)</td></tr>
 *   <tr><td>2 layers</td><td>{@code config.ballastTwoLayersMultiplier} (5x)</td></tr>
 * </table>
 *
 * <p>Which blocks count is driven entirely by the block tag
 * {@code #crazymotives:ballast} (gravel by default), so packs can add their
 * own bed materials without touching code.
 */
public final class Ballast {

	/** Blocks that count as ballast when placed under a rail. */
	public static final TagKey<Block> BALLAST = TagKey.create(
			Registries.BLOCK,
			Identifier.fromNamespaceAndPath(CrazymotivesMod.MOD_ID, "ballast"));

	/** Deepest layer we ever look at. Keeps the per-tick cost at 2 block reads. */
	public static final int MAX_LAYERS = 2;

	private Ballast() {
	}

	/** @return the multiplier for {@code layers} of ballast (0 layers -> 1.0). */
	public static double multiplierForLayers(int layers) {
		CrazymotivesConfig config = CrazymotivesConfig.get();
		if (layers >= 2) {
			return config.ballastTwoLayersMultiplier;
		}
		if (layers == 1) {
			return config.ballastOneLayerMultiplier;
		}
		return 1.0;
	}

	/**
	 * A one-entry memo of the last ballast lookup, meant to be held by a single
	 * minecart. {@link TrackScanner#ballastMultiplier} runs every tick for every
	 * moving cart, so as long as the cart stays on the same rail block we do
	 * zero block reads.
	 *
	 * <p>Not thread safe on purpose - it is only ever touched from the server
	 * thread that ticks the owning entity.
	 */
	public static final class Cache {
		private long pos = Long.MIN_VALUE;
		private double multiplier = 1.0;
		private boolean valid;

		/** @return the cached value for {@code railPos}, or {@code Double.NaN} on a miss. */
		public double get(BlockPos railPos) {
			return (valid && pos == railPos.asLong()) ? multiplier : Double.NaN;
		}

		public double put(BlockPos railPos, double value) {
			pos = railPos.asLong();
			multiplier = value;
			valid = true;
			return value;
		}

		/** Drops the memo, e.g. after a block update near the track. */
		public void invalidate() {
			valid = false;
		}
	}
}
