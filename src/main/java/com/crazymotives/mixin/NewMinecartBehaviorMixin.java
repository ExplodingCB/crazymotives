package com.crazymotives.mixin;

import com.crazymotives.block.HighSpeedRailBlock;
import com.crazymotives.block.ModBlocks;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.PoweredRailBlock;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.entity.vehicle.minecart.NewMinecartBehavior;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.gamerules.GameRule;
import net.minecraft.world.level.gamerules.GameRules;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Two fixes for the new ("minecart improvements") movement system:
 *
 * <ol>
 * <li>{@code getMaxSpeed} reads the {@code max_minecart_speed} game rule, which
 * is gated behind the minecart-improvements feature flag and is simply absent
 * from the rule map in a default world - {@code GameRules#get} then throws.
 * Since {@link AbstractMinecartMixin} puts the golden minecart on this
 * behavior in <em>every</em> world, the lookup falls back to the vanilla
 * default of 8 (8/20 = 0.4 blocks per tick).</li>
 * <li>The boost/brake code identifies powered rails with a hard
 * {@code state.is(Blocks.POWERED_RAIL)} check, which a custom rail block can
 * never satisfy; the high-speed rail is accepted as well so that it really
 * accelerates carts while powered and stops them while unpowered.</li>
 * </ol>
 */
@Mixin(NewMinecartBehavior.class)
public abstract class NewMinecartBehaviorMixin {

	@Redirect(
			method = "getMaxSpeed",
			at = @At(
					value = "INVOKE",
					target = "Lnet/minecraft/world/level/gamerules/GameRules;get(Lnet/minecraft/world/level/gamerules/GameRule;)Ljava/lang/Object;"))
	private static Object crazymotives$getMinecartSpeedRule(GameRules rules, GameRule<?> rule) {
		try {
			return rules.get(rule);
		} catch (IllegalArgumentException absentInThisWorld) {
			// Vanilla default of max_minecart_speed; /20 -> 0.4 blocks per tick.
			return Integer.valueOf(8);
		}
	}

	@Redirect(
			method = {"calculateBoostTrackSpeed", "calculateHaltTrackSpeed"},
			at = @At(
					value = "INVOKE",
					target = "Lnet/minecraft/world/level/block/state/BlockState;is(Ljava/lang/Object;)Z"))
	private static boolean crazymotives$boostOnHighSpeedRail(BlockState state, Object block) {
		return HighSpeedRailBlock.isPoweredRailLike(state, block);
	}

	/**
	 * A powered rail's +0.06 blocks/tick balances against the cart's rolling
	 * drag at about 2.2 blocks/tick, so the high-speed rail's much higher speed
	 * cap would never be reached. Accelerate harder on it.
	 */
	@Inject(method = "calculateBoostTrackSpeed", at = @At("RETURN"), cancellable = true)
	private void crazymotives$highSpeedRailBoost(Vec3 deltaMovement, BlockPos pos, BlockState state,
			CallbackInfoReturnable<Vec3> cir) {
		if (!state.is(ModBlocks.HIGH_SPEED_RAIL) || !state.getValue(PoweredRailBlock.POWERED)) {
			return;
		}

		Vec3 boosted = cir.getReturnValue();
		double length = boosted.length();
		if (length > 0.01) {
			cir.setReturnValue(boosted.normalize().scale(length + HighSpeedRailBlock.EXTRA_BOOST));
		}
	}
}
