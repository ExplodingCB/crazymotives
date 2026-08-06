package com.crazymotives.speed;

import com.crazymotives.block.ModBlocks;
import com.crazymotives.config.CrazymotivesConfig;
import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.vehicle.minecart.AbstractMinecart;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;

import java.util.Collections;
import java.util.Map;
import java.util.WeakHashMap;

/**
 * Reads the track a minecart is currently on and turns it into a speed
 * multiplier.
 *
 * <p>Two independent track bonuses exist today - the rail type (high-speed
 * rail) and the ballast under the rail. They <em>compete</em>: the track
 * multiplier is {@code max(railType, ballast)}, never their product. See
 * {@link SpeedPipeline}.
 */
public final class TrackScanner {

	/**
	 * One tiny ballast memo per living minecart. Weak keys, so a removed cart is
	 * collected normally. Only ever touched from the server thread that ticks
	 * the cart, but wrapped in a synchronized view because entities may be
	 * ticked from different worker threads.
	 */
	private static final Map<AbstractMinecart, Ballast.Cache> BALLAST_CACHES =
			Collections.synchronizedMap(new WeakHashMap<>());

	private TrackScanner() {
	}

	/** @return the rail block position the cart is currently riding. */
	public static BlockPos railPos(AbstractMinecart cart) {
		return cart.getCurrentBlockPosOrRailBelow();
	}

	/**
	 * Ballast bonus for a rail at {@code railPos}: exactly two block reads,
	 * {@code railPos.below()} and {@code railPos.below(2)}.
	 *
	 * @return {@code 1.0} (no bonus), the one-layer or the two-layer multiplier.
	 */
	public static double ballastMultiplier(BlockGetter level, BlockPos railPos) {
		if (level == null || railPos == null) {
			return 1.0;
		}

		BlockState firstLayer = level.getBlockState(railPos.below());
		if (!firstLayer.is(Ballast.BALLAST)) {
			return 1.0;
		}

		BlockState secondLayer = level.getBlockState(railPos.below(2));
		return Ballast.multiplierForLayers(secondLayer.is(Ballast.BALLAST) ? 2 : 1);
	}

	/**
	 * Same as {@link #ballastMultiplier(BlockGetter, BlockPos)}, but memoised
	 * per cart and keyed by the rail position: while a cart stays on the same
	 * block (or shuttles back and forth over one) this costs zero block reads.
	 */
	public static double ballastMultiplier(AbstractMinecart cart, BlockGetter level, BlockPos railPos) {
		if (cart == null) {
			return ballastMultiplier(level, railPos);
		}

		Ballast.Cache cache = BALLAST_CACHES.computeIfAbsent(cart, key -> new Ballast.Cache());
		double cached = cache.get(railPos);
		if (!Double.isNaN(cached)) {
			return cached;
		}
		return cache.put(railPos.immutable(), ballastMultiplier(level, railPos));
	}

	/**
	 * The bonus of the rail block itself. Any rail implementing {@link SpeedRail}
	 * contributes here, which is how new track types plug in.
	 */
	public static double railTypeMultiplier(Level level, BlockPos railPos) {
		if (level == null || railPos == null) {
			return 1.0;
		}
		BlockState state = level.getBlockState(railPos);
		if (state.getBlock() instanceof SpeedRail rail) {
			double multiplier = rail.railSpeedMultiplier(level, railPos, state);
			// values BELOW 1.0 are penalties (wooden rail, copper powered rail) and are
			// returned as-is; railPenalty() applies them so max() cannot discard them.
			return Double.isFinite(multiplier) && multiplier > 0.0 ? multiplier : 1.0;
		}
		if (state.is(ModBlocks.HIGH_SPEED_RAIL)) {
			return CrazymotivesConfig.get().highSpeedRailMultiplier;
		}
		return 1.0;
	}

	/**
	 * The combined track bonus for the block the cart is on.
	 * Track bonuses compete instead of stacking, hence {@code max}.
	 */
	public static double trackMultiplier(AbstractMinecart cart, Level level) {
		if (level == null) {
			return 1.0;
		}
		BlockPos pos = railPos(cart);
		double rail = railTypeMultiplier(level, pos);
		if (rail < 1.0) {
			// A slow rail (wooden, copper) is a hard ceiling on the whole track: gravel
			// underneath must not turn a plank rail into an express line.
			return rail;
		}
		return Math.max(rail, ballastMultiplier(cart, level, pos));
	}

	/**
	 * How much of the cart's own speed ceiling this track may reach. Without this,
	 * every track bonus clamps to the same ceiling and gravel, double gravel and the
	 * high-speed rail all end up exactly as fast.
	 */
	public static double trackCeilingFraction(AbstractMinecart cart, Level level) {
		if (level == null) {
			return 1.0;
		}
		BlockPos pos = railPos(cart);
		if (railTypeMultiplier(level, pos) > 1.0) {
			return 1.0; // high-speed rail: the full ceiling
		}
		double ballast = ballastMultiplier(cart, level, pos);
		CrazymotivesConfig cfg = CrazymotivesConfig.get();
		if (ballast >= cfg.ballastTwoLayersMultiplier) {
			return cfg.ballastTwoLayersCeilingFraction;
		}
		if (ballast > 1.0) {
			return cfg.ballastOneLayerCeilingFraction;
		}
		return 1.0; // plain rail is limited by its multiplier, not the ceiling
	}

	/** Forgets the cached ballast of a cart (used by tests / block updates). */
	public static void forget(AbstractMinecart cart) {
		BALLAST_CACHES.remove(cart);
	}
}
