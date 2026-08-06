package com.crazymotives.speed;

import com.crazymotives.config.CrazymotivesConfig;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.vehicle.minecart.AbstractMinecart;

/**
 * The single place where a minecart's top speed is computed.
 *
 * <pre>
 * final = vanillaBase
 *       * cartTier        (1x vanilla, 5x golden, ... - see {@link TieredMinecart})
 *       * trackMultiplier ( = max(railType, ballast) - track bonuses do NOT stack )
 *       clamped to CONFIG.maxBlocksPerTick
 * </pre>
 *
 * <p>Everything - the {@code AbstractMinecartSpeedMixin} for vanilla carts and
 * each tiered cart's own {@code getMaxSpeed} - funnels through
 * {@link #maxSpeedFor}. Nothing else in the mod is allowed to multiply a speed.
 */
public final class SpeedPipeline {

	private SpeedPipeline() {
	}

	/**
	 * @param cart        the cart being moved (may implement {@link TieredMinecart})
	 * @param level       the server level the cart is in
	 * @param vanillaBase what vanilla would have returned (0.4 blocks/tick by default)
	 * @return the final top speed in blocks per tick
	 */
	public static double maxSpeedFor(AbstractMinecart cart, ServerLevel level, double vanillaBase) {
		if (cart == null || !Double.isFinite(vanillaBase)) {
			return vanillaBase;
		}

		double speed = vanillaBase * cartTierMultiplier(cart) * TrackScanner.trackMultiplier(cart, cart.level());
		return clamp(speed, vanillaBase);
	}

	/** @return the cart's own tier multiplier, {@code 1.0} for a vanilla cart. */
	public static double cartTierMultiplier(AbstractMinecart cart) {
		if (cart instanceof TieredMinecart tiered) {
			double multiplier = tiered.speedMultiplier();
			if (Double.isFinite(multiplier) && multiplier > 0.0) {
				return multiplier;
			}
		}
		return 1.0;
	}

	/**
	 * Clamps to {@code config.maxBlocksPerTick}, but never below the speed
	 * vanilla itself would allow (a low clamp must not slow carts down).
	 */
	public static double clamp(double speed, double vanillaBase) {
		double cap = Math.max(CrazymotivesConfig.get().maxBlocksPerTick, vanillaBase);
		return Math.min(speed, cap);
	}
}
