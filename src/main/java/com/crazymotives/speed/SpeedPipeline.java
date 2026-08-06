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
		return clamp(speed, vanillaBase, cart, TrackScanner.trackCeilingFraction(cart, cart.level()));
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
		return clamp(speed, vanillaBase, null);
	}

	/**
	 * Clamps to the cart's own tier ceiling when it declares one, otherwise to
	 * the global config value; the global value always acts as a hard safety
	 * ceiling on top. Never clamps below what vanilla itself would allow.
	 */
	public static double clamp(double speed, double vanillaBase, AbstractMinecart cart) {
		return clamp(speed, vanillaBase, cart, 1.0);
	}

	public static double clamp(double speed, double vanillaBase, AbstractMinecart cart, double ceilingFraction) {
		double global = CrazymotivesConfig.get().maxBlocksPerTick;
		double cap = global;
		if (cart instanceof TieredMinecart tiered) {
			double tierCap = tiered.maxBlocksPerTick();
			if (Double.isFinite(tierCap) && tierCap > 0.0) {
				cap = Math.min(tierCap, global);
			}
		}
		if (Double.isFinite(ceilingFraction) && ceilingFraction > 0.0 && ceilingFraction < 1.0) {
			cap *= ceilingFraction;
		}
		return Math.min(speed, Math.max(cap, vanillaBase));
	}
}
